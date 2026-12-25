/** Universes advancing in lockstep, side by side, with their histories compared. */
import { useCallback, useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useUi } from '../../app/store'
import { ChartCard, DataTable } from '../../components/charts/ChartCard'
import { LineChart } from '../../components/charts/LineChart'
import { inputClass } from '../../components/form'
import { Button, ConfirmButton, EmptyState, ErrorNote, Spinner } from '../../components/ui'
import { integer, percent } from '../../lib/format'
import { api, errorMessage } from '../../services/api'
import type { UniverseSummary } from '../../types/api'
import type { Multiverse, MultiverseHistory } from '../../types/research'
import { MemberView } from './MemberView'
import { VariantPicker } from './VariantPicker'
import { variantsFor } from './variants'

const CHARTS = [
  ['population', 'Population'],
  ['species', 'Living species'],
  ['morph_diversity', 'Morphological diversity'],
  ['behaviour_diversity', 'Behavioural diversity'],
  ['mean_energy', 'Mean stored energy'],
  ['total_biomass', 'Biomass'],
  ['mean_resource', 'Resources'],
  ['energy_efficiency', 'Energy gained ÷ spent'],
] as const

const colour = (index: number) => `var(--series-${index + 1})`

export function LiveView() {
  const notify = useUi((s) => s.notify)
  const setUniverse = useUi((s) => s.setUniverse)
  const select = useUi((s) => s.select)
  const current = useUi((s) => s.universeId)
  const navigate = useNavigate()
  const [groups, setGroups] = useState<Multiverse[] | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [picked, setPicked] = useState<string | null>(null)
  const [history, setHistory] = useState<{ id: string; members: MultiverseHistory[] } | null>(null)
  const [universes, setUniverses] = useState<UniverseSummary[]>([])
  const [chosen, setChosen] = useState(['Rich resources', 'Poor resources'])
  const [origin, setOrigin] = useState<'fresh' | 'clone'>('fresh')
  const [busy, setBusy] = useState(false)

  const load = useCallback(() => {
    api.multiverses().then(
      (list) => {
        setGroups(list)
        setError(null)
      },
      (e) => setError(errorMessage(e)),
    )
    api.universes().then(setUniverses, () => undefined) // only needed to offer cloning
  }, [])
  useEffect(load, [load])

  const group = groups?.find((g) => g.id === picked) ?? groups?.at(-1) ?? null
  const source = universes.find((u) => u.id === current && u.kind === 'life' && !u.group)

  const groupId = group?.id ?? null
  useEffect(() => {
    if (!groupId) return
    let live = true
    let timer: number | undefined
    const poll = () => {
      api.multiverseHistory(groupId).then(
        (members) => {
          if (!live) return
          setHistory({ id: groupId, members })
          timer = window.setTimeout(poll, 3000)
        },
        () => {
          if (live) timer = window.setTimeout(poll, 5000) // the streams report a lost server
        },
      )
    }
    poll()
    return () => {
      live = false
      window.clearTimeout(timer)
    }
  }, [groupId])

  const act = async (action: () => Promise<unknown>) => {
    try {
      await action()
      load()
    } catch (e) {
      notify(errorMessage(e), 'error')
    }
  }

  const create = async () => {
    setBusy(true)
    await act(async () => {
      const made = await api.createMultiverse({
        name: chosen.join(' / ').slice(0, 60),
        variants: variantsFor(chosen),
        ...(origin === 'clone' && source ? { from_universe: source.id } : {}),
      })
      setPicked(made.id)
      await api.multiverseControl(made.id, { action: 'play', speed: 5 })
    })
    setBusy(false)
  }

  const inspect = (universeId: string, organism: number | null) => {
    setUniverse(universeId)
    select(organism)
    void navigate('/universe')
  }

  if (error) return <ErrorNote message={error} onRetry={load} />
  if (!groups) return <Spinner label="Looking for multiverses" />

  const lead = group?.members[0]
  const data = history && history.id === groupId ? history.members : []
  const x = data[0]?.history.step ?? []

  return (
    <div className="space-y-3">
      <form
        className="panel flex flex-wrap items-end gap-3 p-4"
        onSubmit={(e) => {
          e.preventDefault()
          void create()
        }}
      >
        <VariantPicker chosen={chosen} onChange={setChosen} max={4} />
        <label className="text-[12px] text-ink-2">
          <span className="mb-1 block">Starting point</span>
          <select className={inputClass} value={origin} onChange={(e) => setOrigin(e.target.value as 'fresh' | 'clone')}>
            <option value="fresh">A new world, same seed</option>
            <option value="clone" disabled={!source}>
              {source ? `Copies of “${source.name}” as it is now` : 'Copy of a universe (open one first)'}
            </option>
          </select>
        </label>
        <Button type="submit" variant="primary" icon="multiverse" disabled={busy || chosen.length < 2}>
          {busy ? 'Creating…' : 'Create multiverse'}
        </Button>
      </form>

      {!group || !lead ? (
        <div className="panel min-h-64">
          <EmptyState title="One beginning, several rules">
            <p>Pick two to four variations above. Their universes start identical and then tick together.</p>
          </EmptyState>
        </div>
      ) : (
        <>
          <div className="panel flex flex-wrap items-center gap-2 p-2">
            {groups.length > 1 && (
              <select aria-label="Multiverse" className={`${inputClass} w-56`} value={group.id} onChange={(e) => setPicked(e.target.value)}>
                {groups.map((g) => (
                  <option key={g.id} value={g.id}>
                    {g.name}
                  </option>
                ))}
              </select>
            )}
            <Button
              icon={lead.playing ? 'pause' : 'play'}
              variant="primary"
              onClick={() => void act(() => api.multiverseControl(group.id, { action: lead.playing ? 'pause' : 'play' }))}
            >
              {lead.playing ? 'Pause all' : 'Play all'}
            </Button>
            <Button icon="step" disabled={lead.playing} onClick={() => void act(() => api.multiverseControl(group.id, { action: 'step' }))}>
              Step all
            </Button>
            <label className="flex items-center gap-2 text-[12px] text-ink-3">
              Speed
              <select
                className={`${inputClass} w-32`}
                value={lead.speed}
                onChange={(e) => void act(() => api.multiverseControl(group.id, { action: 'speed', speed: Number(e.target.value) }))}
              >
                {[2, 5, 10, 20].map((s) => (
                  <option key={s} value={s}>
                    {s} ticks/s
                  </option>
                ))}
              </select>
            </label>
            <div className="ml-auto">
              <ConfirmButton
                label="Delete"
                confirm="Confirm delete"
                onConfirm={() =>
                  void act(async () => {
                    await api.deleteMultiverse(group.id)
                    setPicked(null)
                  })
                }
              />
            </div>
          </div>

          <div className={`grid gap-3 sm:grid-cols-2 ${group.members.length > 2 ? '2xl:grid-cols-4' : ''}`}>
            {group.members.map((member, i) => (
              <MemberView key={member.id} member={member} colour={colour(i)} onInspect={(o) => inspect(member.id, o)} />
            ))}
          </div>

          <section className="panel p-4">
            <h3 className="mb-2 text-[13px] font-medium">Since the start</h3>
            <DataTable
              headers={['Universe', 'Births', 'Deaths', 'Mutations', 'New species', 'Extinctions', 'Wounds healed']}
              rows={data.map((m) => {
                const t = m.totals
                const wounds = (t.regeneration_success ?? 0) + (t.regeneration_failure ?? 0)
                return [
                  m.label,
                  integer(t.births ?? 0),
                  integer(t.deaths ?? 0),
                  integer(t.mutations ?? 0),
                  integer(t.speciations ?? 0),
                  integer(t.extinctions ?? 0),
                  wounds ? percent((t.regeneration_success ?? 0) / wounds) : 'none yet',
                ]
              })}
            />
          </section>

          <div className="grid gap-3 lg:grid-cols-2">
            {CHARTS.map(([key, heading]) => (
              <ChartCard
                key={key}
                title={heading}
                table={{
                  headers: ['Tick', ...data.map((m) => m.label)],
                  rows: x.map((tick, i) => [tick, ...data.map((m) => m.history[key]?.[i] ?? null)]),
                }}
              >
                <LineChart
                  zero
                  height={150}
                  label={`${heading} in each universe`}
                  xLabel="tick"
                  x={x}
                  series={data.map((m, i) => ({ name: m.label, color: colour(i), values: m.history[key] ?? [] }))}
                />
              </ChartCard>
            ))}
          </div>
        </>
      )}
    </div>
  )
}

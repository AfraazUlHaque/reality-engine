/** Everything measured: population dynamics, genealogy, traits, survival and discovery results. */
import { useCallback, useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useUi } from '../../app/store'
import { inputClass } from '../../components/form'
import { EmptyState, ErrorNote, PageHeader, Spinner, Tabs } from '../../components/ui'
import { useMeta } from '../../hooks/useMeta'
import { integer } from '../../lib/format'
import { api, errorMessage } from '../../services/api'
import type { Analytics, UniverseSummary } from '../../types/api'
import { DiscoveryPanel } from './DiscoveryPanel'
import { LineageTree } from './LineageTree'
import { PopulationPanel } from './PopulationPanel'
import { TraitsPanel } from './TraitsPanel'

type Tab = 'population' | 'lineage' | 'traits' | 'discovery'

const TABS: ReadonlyArray<{ id: Tab; label: string }> = [
  { id: 'population', label: 'Population' },
  { id: 'lineage', label: 'Lineage' },
  { id: 'traits', label: 'Traits and survival' },
  { id: 'discovery', label: 'Discovery results' },
]

/** The analytics of one universe, refreshed while the screen is open. */
function useAnalytics(id: string | null) {
  const [data, setData] = useState<(Analytics & { id: string }) | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    if (!id) return
    let live = true
    let timer: number | undefined
    const load = async () => {
      try {
        const next = await api.analytics(id)
        if (!live) return
        setData({ ...next, id })
        setError(null)
      } catch (e) {
        if (!live) return
        setError(errorMessage(e))
      }
      timer = window.setTimeout(load, 4000)
    }
    void load()
    return () => {
      live = false
      window.clearTimeout(timer)
    }
  }, [id])

  return { data: data && data.id === id ? data : null, error }
}

export default function ObservatoryPage() {
  const navigate = useNavigate()
  const { meta } = useMeta()
  const current = useUi((s) => s.universeId)
  const setUniverse = useUi((s) => s.setUniverse)
  const select = useUi((s) => s.select)
  const [universes, setUniverses] = useState<UniverseSummary[] | null>(null)
  const [listError, setListError] = useState<string | null>(null)
  const [tab, setTab] = useState<Tab>('population')

  const loadUniverses = useCallback(() => {
    api.universes().then(
      (all) => {
        setUniverses(all.filter((u) => u.kind === 'life'))
        setListError(null)
      },
      (e) => setListError(errorMessage(e)),
    )
  }, [])
  useEffect(loadUniverses, [loadUniverses])

  const id = universes?.find((u) => u.id === current)?.id ?? universes?.[0]?.id ?? null
  const { data, error } = useAnalytics(tab === 'discovery' ? null : id)

  const inspect = (organism: number) => {
    setUniverse(id)
    select(organism)
    void navigate('/universe')
  }

  return (
    <div className="flex h-full min-h-0 flex-col">
      <PageHeader title="Observatory" subtitle="Measurements from the running simulation and from discovery runs.">
        {!!universes?.length && tab !== 'discovery' && (
          <div className="ml-auto flex items-center gap-3 text-[12px]">
            <label className="flex items-center gap-2 text-ink-3">
              Universe
              <select className={`${inputClass} w-44`} value={id ?? ''} onChange={(e) => setUniverse(e.target.value)}>
                {universes.map((u) => (
                  <option key={u.id} value={u.id}>
                    {u.name}
                  </option>
                ))}
              </select>
            </label>
            {data && <span className="text-ink-3 num">tick {integer(data.step)}</span>}
            {id && (
              <span className="flex items-center gap-1 text-ink-2">
                <a className="rounded-lg px-2.5 py-1 transition hover:bg-white/[0.07] hover:text-accent" href={`/api/universes/${id}/export?format=csv`} download>
                  CSV
                </a>
                <a className="rounded-lg px-2.5 py-1 transition hover:bg-white/[0.07] hover:text-accent" href={`/api/universes/${id}/export?format=json`} download>
                  JSON
                </a>
                <a className="rounded-lg px-2.5 py-1 transition hover:bg-white/[0.07] hover:text-accent" href={`/api/reports/universe/${id}?format=pdf`} download>
                  Report
                </a>
              </span>
            )}
          </div>
        )}
      </PageHeader>
      <Tabs label="Observatory views" tabs={TABS} value={tab} onChange={setTab} />

      <div key={tab} className="min-h-0 flex-1 overflow-y-auto p-3">
        {tab === 'discovery' ? (
          <DiscoveryPanel />
        ) : listError ? (
          <ErrorNote message={listError} onRetry={loadUniverses} />
        ) : universes && !universes.length ? (
          <EmptyState title="Nothing to measure yet">
            <p>Open the Universe screen to start one; its history appears here.</p>
          </EmptyState>
        ) : error && !data ? (
          <ErrorNote message={error} />
        ) : !data ? (
          <Spinner label="Measuring" />
        ) : tab === 'population' ? (
          <PopulationPanel data={data} />
        ) : tab === 'traits' ? (
          <TraitsPanel data={data} meta={meta} />
        ) : (
          <div className="panel p-4">
            <LineageTree nodes={data.lineage} species={data.species} step={data.step} onPick={inspect} />
          </div>
        )}
      </div>
    </div>
  )
}

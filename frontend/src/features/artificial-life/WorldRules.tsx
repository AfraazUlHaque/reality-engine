/** Every rule of a universe: build a new one from them, or change a running one. */
import { useCallback, useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useUi } from '../../app/store'
import { inputClass } from '../../components/form'
import { Button, ErrorNote, Slider } from '../../components/ui'
import { number, title } from '../../lib/format'
import { api, errorMessage } from '../../services/api'
import type { Meta, UniverseDetail } from '../../types/api'
import { GROUPS, type Field } from './ruleGroups'

type Params = Record<string, unknown>

const same = (a: unknown, b: unknown) => JSON.stringify(a) === JSON.stringify(b)

export function WorldRules({ meta }: { meta: Meta }) {
  const notify = useUi((s) => s.notify)
  const current = useUi((s) => s.universeId)
  const setUniverse = useUi((s) => s.setUniverse)
  const navigate = useNavigate()
  const defaults = meta.presets.genesis!.params
  const [preset, setPreset] = useState('genesis')
  const [draft, setDraft] = useState<Params>(defaults)
  const [name, setName] = useState('')
  const [world, setWorld] = useState<UniverseDetail | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  const loadWorld = useCallback(() => {
    if (!current) return
    api.universe(current).then(
      (found) => setWorld(found.kind === 'life' ? found : null),
      () => setWorld(null), // it may have been deleted; the form still creates new ones
    )
  }, [current])
  useEffect(loadWorld, [loadWorld])

  const choosePreset = (key: string) => {
    setPreset(key)
    setDraft(meta.presets[key]!.params)
  }
  const set = (key: string, value: unknown) => setDraft((d) => ({ ...d, [key]: value }))

  const running = world && world.id === current ? world : null
  const pending = running?.params
    ? Object.keys(draft).filter((k) => !meta.structural.includes(k) && !same(draft[k], running.params![k]))
    : []

  const act = async (action: () => Promise<unknown>) => {
    setBusy(true)
    setError(null)
    try {
      await action()
    } catch (e) {
      setError(errorMessage(e))
    }
    setBusy(false)
  }

  const create = () =>
    act(async () => {
      const made = await api.createUniverse({ preset, name: name.trim() || `${meta.presets[preset]!.label} (edited)`, overrides: draft })
      await api.control(made.id, { action: 'play' })
      setUniverse(made.id)
      void navigate('/universe')
    })

  const apply = () =>
    act(async () => {
      await api.setParams(running!.id, Object.fromEntries(pending.map((k) => [k, draft[k]])))
      notify(`Changed ${pending.length} rule${pending.length === 1 ? '' : 's'} of “${running!.name}”`)
      loadWorld()
    })

  const disturb = (kind: string) =>
    act(async () => {
      await api.intervene(running!.id, { kind })
      notify(meta.interventions[kind] ?? kind)
    })

  const slider = ({ key, label, step, help, max }: Field) => {
    const schema = meta.schema[key]!
    return (
      <Slider
        key={key}
        label={label}
        help={help}
        value={draft[key] as number}
        min={schema.minimum ?? 0}
        max={Math.max(max ?? schema.maximum ?? 1, draft[key] as number)}
        step={step}
        format={number}
        changed={!same(draft[key], defaults[key])}
        onCommit={(v) => set(key, v)}
      />
    )
  }

  const founders = draft.founders as string[]

  return (
    <div className="space-y-3">
      <div className="panel flex flex-wrap items-end gap-3 p-4">
        <label className="text-[12px] text-ink-2">
          <span className="mb-1 block">Start from</span>
          <select className={inputClass} value={preset} onChange={(e) => choosePreset(e.target.value)}>
            {Object.entries(meta.presets).map(([key, p]) => (
              <option key={key} value={key}>
                {p.label}
              </option>
            ))}
          </select>
        </label>
        <label className="text-[12px] text-ink-2">
          <span className="mb-1 block">Seed</span>
          <input className={`${inputClass} w-28`} type="number" min={0} value={draft.seed as number} onChange={(e) => set('seed', Math.max(0, Math.round(Number(e.target.value)) || 0))} />
        </label>
        <label className="min-w-40 flex-1 text-[12px] text-ink-2">
          <span className="mb-1 block">Name</span>
          <input className={`${inputClass} w-full`} maxLength={60} placeholder={`${meta.presets[preset]!.label} (edited)`} value={name} onChange={(e) => setName(e.target.value)} />
        </label>
        <Button variant="primary" icon="play" disabled={busy || !founders.length} onClick={() => void create()}>
          Create and run
        </Button>
        {running && (
          <Button disabled={busy || !pending.length} onClick={() => void apply()}>
            {pending.length
              ? `Apply ${pending.length} change${pending.length === 1 ? '' : 's'} to “${running.name}”`
              : `No changes for “${running.name}”`}
          </Button>
        )}
      </div>
      {error && <ErrorNote message={error} />}
      {running && pending.length > 0 && (
        <p className="text-[11.5px] text-ink-3">
          Would change: {pending.map((k) => `${k.replaceAll('_', ' ')} ${String(running.params![k])} → ${String(draft[k])}`).join(', ')}.
          Founding settings only take effect in a new universe.
        </p>
      )}

      <div className="grid gap-3 lg:grid-cols-2 2xl:grid-cols-3">
        {GROUPS.map((group) => (
          <section key={group.title} className="panel p-4">
            <h3 className="text-[13px] font-medium">{group.title}</h3>
            <p className="mb-1 text-[11.5px] text-ink-3">{group.note}</p>
            {group.fields.map(slider)}
            {group.title === 'Founding the world' && (
              <fieldset className="mt-1">
                <legend className="text-[12px] text-ink-2">Founding body plans</legend>
                <div className="mt-1 flex flex-wrap gap-x-3 gap-y-1">
                  {meta.archetypes.map((a) => (
                    <label key={a.name} className="flex items-center gap-1.5 text-[12px]" title={a.description}>
                      <input
                        type="checkbox"
                        className="accent-accent"
                        checked={founders.includes(a.name)}
                        onChange={() =>
                          set('founders', founders.includes(a.name) ? founders.filter((f) => f !== a.name) : [...founders, a.name])
                        }
                      />
                      {title(a.name)}
                    </label>
                  ))}
                </div>
              </fieldset>
            )}
            {group.title === 'Reproduction and evolution' && (
              <label className="mt-1 flex items-center gap-2 text-[12px] text-ink-2">
                <input type="checkbox" className="accent-accent" checked={draft.predation as boolean} onChange={(e) => set('predation', e.target.checked)} />
                Larger organisms can bite smaller ones
              </label>
            )}
          </section>
        ))}
      </div>

      {running && (
        <section className="panel flex flex-wrap items-center gap-2 p-4">
          <span className="text-[13px] font-medium">Disturb “{running.name}” now</span>
          {['drought', 'heatwave', 'cull'].map((kind) => (
            <Button key={kind} disabled={busy} onClick={() => void disturb(kind)} title={meta.interventions[kind]}>
              {title(kind === 'cull' ? 'plague' : kind)}
            </Button>
          ))}
          <span className="text-[11.5px] text-ink-3">
            Local ones (meteor, bloom, walls, wounds, seeding) are tools on the Universe screen.
          </span>
        </section>
      )}
    </div>
  )
}

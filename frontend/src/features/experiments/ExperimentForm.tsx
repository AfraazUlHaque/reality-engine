/** Describes a comparison: which methods and selection strategies, over which seeds. */
import { Checkbox, Field, inputClass, NumberField } from '../../components/form'
import { LawFields } from '../../components/LawFields'
import { Button } from '../../components/ui'
import { methodName, title } from '../../lib/format'
import type { ExperimentConfig, ScientistCatalog } from '../../types/research'

export const MAX_RUNS = 60

interface Props {
  catalog: ScientistCatalog
  draft: ExperimentConfig
  onChange: (draft: ExperimentConfig) => void
  onRun: () => void
  onSave: () => void
  busy: boolean
}

export function ExperimentForm({ catalog, draft, onChange, onRun, onSave, busy }: Props) {
  const set = (changes: Partial<ExperimentConfig>) => onChange({ ...draft, ...changes })
  const toggle = (list: string[], item: string) =>
    list.includes(item) ? list.filter((x) => x !== item) : [...list, item]
  const firstSeed = draft.seeds[0] ?? 0
  const setSeeds = (first: number, count: number) =>
    set({ seeds: Array.from({ length: Math.min(Math.max(count, 1), 20) }, (_, i) => first + i) })
  const total = draft.methods.length * draft.strategies.length * draft.seeds.length
  const ready = draft.name.trim() !== '' && total > 0 && total <= MAX_RUNS

  return (
    <form
      className="space-y-3"
      noValidate
      onSubmit={(e) => {
        e.preventDefault()
        onRun()
      }}
    >
      <Field label="Name">
        <input className={inputClass} value={draft.name} maxLength={80} onChange={(e) => set({ name: e.target.value })} />
      </Field>
      <Field label="Question to investigate">
        <select className={inputClass} value={draft.problem} onChange={(e) => set({ problem: e.target.value })}>
          {catalog.problems.map((p) => (
            <option key={p.key} value={p.key}>
              {p.title}
            </option>
          ))}
        </select>
      </Field>

      <fieldset className="space-y-1">
        <legend className="mb-1 text-[12px] text-ink-2">Discovery methods</legend>
        {Object.keys(catalog.methods).map((m) => (
          <Checkbox
            key={m}
            label={methodName(m)}
            hint={catalog.methods[m]}
            checked={draft.methods.includes(m)}
            onChange={() => set({ methods: toggle(draft.methods, m) })}
          />
        ))}
      </fieldset>

      <fieldset className="flex flex-wrap gap-x-4 gap-y-1">
        <legend className="mb-1 text-[12px] text-ink-2">Experiment selection</legend>
        {Object.keys(catalog.strategies).map((s) => (
          <Checkbox
            key={s}
            label={title(s)}
            hint={catalog.strategies[s]}
            checked={draft.strategies.includes(s)}
            onChange={() => set({ strategies: toggle(draft.strategies, s) })}
          />
        ))}
      </fieldset>

      <div className="grid grid-cols-2 gap-2">
        <NumberField label="Experiments" value={draft.rounds} onChange={(rounds) => set({ rounds })} min={2} max={30} />
        <NumberField label="Observations each" value={draft.samples} onChange={(samples) => set({ samples })} min={4} max={100} />
        <NumberField label="Measurement noise" value={draft.noise} onChange={(noise) => set({ noise })} min={0} max={0.5} step={0.01} />
        <NumberField label="Candidate pool" value={draft.pool_size} onChange={(pool_size) => set({ pool_size })} min={30} max={400} step={10} />
        <NumberField label="First seed" value={firstSeed} onChange={(v) => setSeeds(v, draft.seeds.length)} min={0} max={100000} />
        <NumberField label="Seeds" value={draft.seeds.length} onChange={(n) => setSeeds(firstSeed, n)} min={1} max={20} />
      </div>

      {draft.methods.includes('hybrid') && (
        <div className="flex flex-wrap gap-x-3 gap-y-1">
          <span className="w-full text-[11px] text-ink-3">Parts of the hybrid (switch one off for an ablation)</span>
          {(['neural', 'motifs', 'genetic'] as const).map((key) => (
            <Checkbox key={key} label={key} checked={draft[key]} onChange={(v) => set({ [key]: v })} />
          ))}
        </div>
      )}

      <LawFields laws={catalog.laws} values={draft.laws} onChange={(laws) => set({ laws })} />

      <p className={`text-[11.5px] ${total > MAX_RUNS ? 'text-rose' : 'text-ink-3'}`}>
        {total} runs planned{total > MAX_RUNS ? `; the limit is ${MAX_RUNS}` : ''}. A run takes a minute or more on a laptop.
      </p>
      <div className="flex gap-2">
        <Button variant="primary" type="submit" icon="experiments" disabled={busy || !ready} className="flex-1 justify-center">
          {busy ? 'Starting…' : 'Run experiment'}
        </Button>
        <Button type="button" onClick={onSave} disabled={!ready}>
          Save settings
        </Button>
      </div>
    </form>
  )
}

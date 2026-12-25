/** Sets up one investigation: what to study, how to model it and how to choose experiments. */
import { useState } from 'react'
import { useUi } from '../../app/store'
import { Checkbox, Field, inputClass, NumberField, Segmented } from '../../components/form'
import { LawFields } from '../../components/LawFields'
import { Button } from '../../components/ui'
import { methodName, title } from '../../lib/format'
import { api, errorMessage } from '../../services/api'
import type { RunJob, ScientistCatalog } from '../../types/research'

export function RunForm({ catalog, onStarted }: { catalog: ScientistCatalog; onStarted: (job: RunJob) => void }) {
  const notify = useUi((s) => s.notify)
  const universeId = useUi((s) => s.universeId)
  const [problem, setProblem] = useState('metabolism')
  const [method, setMethod] = useState('hybrid')
  const [strategy, setStrategy] = useState('active')
  const [rounds, setRounds] = useState(8)
  const [samples, setSamples] = useState(24)
  const [noise, setNoise] = useState(0.05)
  const [seed, setSeed] = useState(0)
  const [parts, setParts] = useState({ neural: true, motifs: true, genetic: true })
  const [fromUniverse, setFromUniverse] = useState(false)
  const [laws, setLaws] = useState<Record<string, number>>({})
  const [busy, setBusy] = useState(false)

  const chosen = catalog.problems.find((p) => p.key === problem)!

  const start = async () => {
    setBusy(true)
    try {
      const job = await api.startRun({
        problem,
        method,
        strategy,
        rounds,
        samples,
        noise,
        seed,
        ...parts,
        laws,
        ...(fromUniverse && universeId ? { universe_id: universeId } : {}),
      })
      onStarted(job)
    } catch (e) {
      notify(errorMessage(e), 'error')
    } finally {
      setBusy(false)
    }
  }

  return (
    <form
      className="space-y-3"
      // The browser's step check rejects coefficient defaults that are not on the step grid, and it does so
      // silently for fields inside the closed panel. Fields clamp to their range and the server validates.
      noValidate
      onSubmit={(e) => {
        e.preventDefault()
        void start()
      }}
    >
      <fieldset>
        <legend className="eyebrow mb-2">Question to investigate</legend>
        <div className="space-y-1.5">
          {catalog.problems.map((p) => (
            <label
              key={p.key}
              className={`block cursor-pointer rounded-xl border px-3 py-2 transition has-focus-visible:outline-2 has-focus-visible:outline-accent ${
                p.key === problem
                  ? 'border-accent/50 bg-accent/10'
                  : 'border-line bg-white/[0.02] hover:border-line-strong hover:bg-white/[0.05]'
              }`}
            >
              <input type="radio" name="problem" className="sr-only" checked={p.key === problem} onChange={() => setProblem(p.key)} />
              <span className="block text-[13px] font-medium text-ink">{p.title.split(':')[0]}</span>
              <span className="block text-[11px] leading-snug text-ink-3">{p.summary}</span>
            </label>
          ))}
        </div>
      </fieldset>

      <Field label="Discovery method" hint={catalog.methods[method]}>
        <select value={method} onChange={(e) => setMethod(e.target.value)} className={inputClass}>
          {Object.keys(catalog.methods).map((m) => (
            <option key={m} value={m}>
              {methodName(m)}
            </option>
          ))}
        </select>
        <span className="mt-1 block text-[11px] leading-snug text-ink-3">{catalog.methods[method]}</span>
      </Field>

      <Segmented
        label="How experiments are chosen"
        value={strategy}
        onChange={setStrategy}
        options={Object.entries(catalog.strategies).map(([id, hint]) => ({ id, label: title(id), hint }))}
      />
      <p className="-mt-2 text-[11px] leading-snug text-ink-3">{catalog.strategies[strategy]}</p>

      <div className="grid grid-cols-2 gap-2">
        <NumberField label="Experiments" value={rounds} onChange={setRounds} min={2} max={30} />
        <NumberField label="Observations each" value={samples} onChange={setSamples} min={4} max={100} />
        <NumberField label="Measurement noise" value={noise} onChange={setNoise} min={0} max={0.5} step={0.01} hint="Fraction of the signal's spread" />
        <NumberField label="Random seed" value={seed} onChange={setSeed} min={0} max={100000} />
      </div>

      {method === 'hybrid' && (
        <div className="flex flex-wrap gap-x-3 gap-y-1">
          <span className="w-full text-[11px] text-ink-3">Parts of the hybrid (switch one off for an ablation)</span>
          {(['neural', 'motifs', 'genetic'] as const).map((key) => (
            <Checkbox key={key} label={key} checked={parts[key]} onChange={(v) => setParts((p) => ({ ...p, [key]: v }))} />
          ))}
        </div>
      )}

      <Checkbox
        label="Study the rules of the universe I am watching"
        checked={fromUniverse}
        onChange={setFromUniverse}
        hint="Uses that universe's coefficients as the hidden truth"
      />

      <LawFields laws={catalog.laws} values={laws} onChange={setLaws} />

      <Button variant="primary" type="submit" disabled={busy} icon="scientist" className="w-full justify-center">
        {busy ? 'Starting…' : 'Start investigation'}
      </Button>
      <p className="text-[11px] leading-snug text-ink-3">
        The scientist sees only noisy measurements of {chosen.variables.map((v) => v.name).join(', ')} and {chosen.target.label}.
        The true rule is used afterwards, to score it.
      </p>
    </form>
  )
}

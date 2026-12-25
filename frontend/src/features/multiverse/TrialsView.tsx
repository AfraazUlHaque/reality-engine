/** Head-less trials: the same variants over several seeds, so differences can be judged. */
import { useEffect, useState } from 'react'
import { useUi } from '../../app/store'
import { inputClass } from '../../components/form'
import { JobList } from '../../components/jobs'
import { Button, EmptyState, ErrorNote, Spinner } from '../../components/ui'
import { useJob, useJobList } from '../../hooks/useJobs'
import { useMeta } from '../../hooks/useMeta'
import { integer } from '../../lib/format'
import { api, errorMessage } from '../../services/api'
import { TrialResults } from './TrialResults'
import { VariantPicker } from './VariantPicker'
import { variantsFor } from './variants'

export function TrialsView() {
  const notify = useUi((s) => s.notify)
  const { meta } = useMeta()
  const [chosen, setChosen] = useState(['Baseline', 'High mutation'])
  const [preset, setPreset] = useState('genesis')
  const [seeds, setSeeds] = useState(3)
  const [ticks, setTicks] = useState(800)
  const [assay, setAssay] = useState(true)
  const [picked, setPicked] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const { jobs, reload } = useJobList(api.trials)
  const selected = picked ?? jobs?.[0]?.id ?? null
  const { job, error } = useJob(selected, api.trial)

  const status = job?.status
  useEffect(() => {
    if (status) reload()
  }, [status, reload])

  const act = async (action: () => Promise<unknown>) => {
    try {
      await action()
      reload()
    } catch (e) {
      notify(errorMessage(e), 'error')
    }
  }

  const start = async () => {
    setBusy(true)
    await act(async () => {
      const made = await api.startTrial({
        name: chosen.join(' / ').slice(0, 80),
        preset,
        overrides: {},
        variants: variantsFor(chosen),
        seeds: Array.from({ length: seeds }, (_, i) => i + 1),
        ticks,
        regeneration_assay: assay,
      })
      setPicked(made.id)
    })
    setBusy(false)
  }

  return (
    <div className="flex h-full min-h-0 gap-3 max-md:h-auto max-md:flex-col">
      <aside className="panel w-[264px] shrink-0 space-y-4 overflow-y-auto p-4 max-md:w-full max-md:overflow-visible xl:w-[300px]">
        <form
          noValidate // the server validates and reports what is wrong
          className="space-y-3"
          onSubmit={(e) => {
            e.preventDefault()
            void start()
          }}
        >
          <VariantPicker chosen={chosen} onChange={setChosen} max={6} />
          <label className="block text-[12px] text-ink-2">
            <span className="mb-1 block">World</span>
            <select className={`${inputClass} w-full`} value={preset} onChange={(e) => setPreset(e.target.value)}>
              {Object.entries(meta?.presets ?? { genesis: { label: 'Genesis' } }).map(([key, p]) => (
                <option key={key} value={key}>
                  {p.label}
                </option>
              ))}
            </select>
          </label>
          <div className="grid grid-cols-2 gap-2">
            <label className="text-[12px] text-ink-2">
              <span className="mb-1 block">Seeds</span>
              <input
                className={`${inputClass} w-full`}
                type="number"
                min={1}
                max={8}
                value={seeds}
                onChange={(e) => setSeeds(Math.max(1, Math.min(8, Math.round(Number(e.target.value)) || 1)))}
              />
            </label>
            <label className="text-[12px] text-ink-2">
              <span className="mb-1 block">Ticks each</span>
              <input
                className={`${inputClass} w-full`}
                type="number"
                min={100}
                max={6000}
                step={100}
                value={ticks}
                onChange={(e) => setTicks(Number(e.target.value))}
              />
            </label>
          </div>
          <label className="flex items-start gap-2 text-[12px] text-ink-2">
            <input type="checkbox" className="mt-0.5 accent-accent" checked={assay} onChange={(e) => setAssay(e.target.checked)} />
            <span>At the end, wound a sample of organisms and measure who regrows</span>
          </label>
          <p className="text-[11.5px] text-ink-3">
            {chosen.length * seeds} universes, {integer(chosen.length * seeds * ticks)} ticks in total. Expect about a
            minute per 2,000 ticks on a laptop.
          </p>
          <Button type="submit" variant="primary" icon="play" className="w-full justify-center" disabled={busy || !chosen.length}>
            {busy ? 'Starting…' : 'Run trial'}
          </Button>
        </form>
        <section>
          <h2 className="mb-1.5 eyebrow">Trials</h2>
          <JobList
            jobs={jobs ?? []}
            selected={selected}
            onSelect={setPicked}
            empty="No trials yet."
            detail={(j) => `${j.config.seeds.length} seeds · ${integer(j.config.ticks)} ticks`}
          />
        </section>
      </aside>

      <section className="min-w-0 flex-1 overflow-y-auto max-md:flex-none max-md:overflow-visible">
        {job ? (
          <TrialResults
            key={job.id}
            job={job}
            onCancel={() => void act(() => api.cancelJob('multiverse/trials', job.id))}
            onDelete={() =>
              void act(async () => {
                await api.deleteJob('multiverse/trials', job.id)
                setPicked(null)
              })
            }
          />
        ) : error ? (
          <ErrorNote message={error} />
        ) : selected ? (
          <Spinner label="Opening the trial" />
        ) : (
          <div className="panel h-full min-h-64">
            <EmptyState title="Is the difference real?">
              <p>One universe is an anecdote. A trial repeats every variant over several seeds and reports the spread.</p>
            </EmptyState>
          </div>
        )}
      </section>
    </div>
  )
}

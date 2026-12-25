import { useCallback, useEffect, useState } from 'react'
import { useUi } from '../../app/store'
import { JobList } from '../../components/jobs'
import { EmptyState, ErrorNote, IconButton, PageHeader, Spinner } from '../../components/ui'
import { useCatalog } from '../../hooks/useCatalog'
import { useJob, useJobList } from '../../hooks/useJobs'
import { methodName } from '../../lib/format'
import { api, errorMessage } from '../../services/api'
import type { ExperimentConfig } from '../../types/research'
import { ExperimentForm } from './ExperimentForm'
import { ExperimentView } from './ExperimentView'

const DEFAULT: ExperimentConfig = {
  name: 'Active against random',
  problem: 'metabolism',
  methods: ['hybrid'],
  strategies: ['random', 'active'],
  rounds: 8,
  samples: 24,
  noise: 0.05,
  seeds: [0, 1, 2],
  pool_size: 120,
  neural: true,
  motifs: true,
  genetic: true,
  laws: {},
}

type Saved = Array<{ id: string; config: ExperimentConfig }>

export default function ExperimentsPage() {
  const notify = useUi((s) => s.notify)
  const { catalog, error: catalogError, retry } = useCatalog()
  const [draft, setDraft] = useState(DEFAULT)
  const [saved, setSaved] = useState<Saved>([])
  const [picked, setPicked] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const { jobs, reload } = useJobList(api.experiments)
  const selected = picked ?? jobs?.[0]?.id ?? null
  const { job, error } = useJob(selected, api.experiment)

  const loadSaved = useCallback(
    () => api.configs().then(setSaved, (e) => notify(errorMessage(e), 'error')),
    [notify],
  )
  useEffect(() => {
    void loadSaved()
  }, [loadSaved])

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

  const start = async (config: ExperimentConfig) => {
    setBusy(true)
    await act(async () => setPicked((await api.startExperiment(config)).id))
    setBusy(false)
  }

  if (catalogError) {
    return (
      <div className="grid h-full place-items-center">
        <ErrorNote message={catalogError} onRetry={retry} />
      </div>
    )
  }
  if (!catalog) return <Spinner label="Loading the experiment builder" />

  return (
    <div className="flex h-full min-h-0 flex-col">
      <PageHeader title="Experiments" subtitle="Compare discovery methods and selection strategies over fixed seeds." />
      <div className="flex min-h-0 flex-1 gap-3 p-3 max-md:flex-col max-md:overflow-y-auto">
        <aside className="panel w-[280px] shrink-0 space-y-5 overflow-y-auto p-4 max-md:w-full max-md:overflow-visible xl:w-[320px]">
          <ExperimentForm
            catalog={catalog}
            draft={draft}
            onChange={setDraft}
            busy={busy}
            onRun={() => void start(draft)}
            onSave={() =>
              void act(async () => {
                await api.saveConfig(draft)
                notify(`Saved “${draft.name}”`)
                await loadSaved()
              })
            }
          />
          {saved.length > 0 && (
            <section>
              <h2 className="mb-1.5 eyebrow">Saved settings</h2>
              <ul className="space-y-1">
                {saved.map(({ id, config }) => (
                  <li key={id} className="flex items-center gap-1 rounded-lg border border-line pl-2.5">
                    <button type="button" className="min-w-0 flex-1 py-1.5 text-left hover:text-accent" onClick={() => setDraft(config)}>
                      <span className="block truncate text-[12.5px]">{config.name}</span>
                      <span className="block truncate text-[11px] text-ink-3">
                        {config.problem} · {config.methods.map(methodName).join(', ')}
                      </span>
                    </button>
                    <IconButton
                      label={`Delete saved settings ${config.name}`}
                      icon="trash"
                      className="size-7"
                      side="left"
                      onClick={() =>
                        void act(async () => {
                          await api.deleteConfig(id)
                          await loadSaved()
                        })
                      }
                    />
                  </li>
                ))}
              </ul>
            </section>
          )}
          <section>
            <h2 className="mb-1.5 eyebrow">Experiments</h2>
            <JobList
              jobs={jobs ?? []}
              selected={selected}
              onSelect={setPicked}
              empty="No experiments yet."
              detail={(j) => `${j.config.problem} · ${new Date(j.created * 1000).toLocaleString()}`}
            />
          </section>
        </aside>

        <section className="min-w-0 flex-1 overflow-y-auto max-md:flex-none max-md:overflow-visible">
          {job ? (
            <ExperimentView
              key={job.id}
              job={job}
              catalog={catalog}
              onCancel={() => void act(() => api.cancelJob('experiments', job.id))}
              onRepeat={() => void start(job.config)}
              onDelete={() =>
                void act(async () => {
                  await api.deleteJob('experiments', job.id)
                  setPicked(null)
                })
              }
            />
          ) : error ? (
            <ErrorNote message={error} />
          ) : selected ? (
            <Spinner label="Opening the experiment" />
          ) : (
            <div className="panel h-full">
              <EmptyState title="Does choosing experiments well pay off?">
                <p>
                  Run the same methods with active and random experiment selection over several seeds. The results show
                  learning curves, recovery rates and a paired test, and can be exported as a report.
                </p>
              </EmptyState>
            </div>
          )}
        </section>
      </div>
    </div>
  )
}

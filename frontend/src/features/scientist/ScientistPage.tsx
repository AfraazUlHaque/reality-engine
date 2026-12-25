import { useEffect, useState } from 'react'
import { useUi } from '../../app/store'
import { JobList } from '../../components/jobs'
import { EmptyState, ErrorNote, PageHeader, Spinner } from '../../components/ui'
import { useCatalog } from '../../hooks/useCatalog'
import { useJob, useJobList } from '../../hooks/useJobs'
import { number } from '../../lib/format'
import { api, errorMessage } from '../../services/api'
import { RunForm } from './RunForm'
import { RunView } from './RunView'

export default function ScientistPage() {
  const notify = useUi((s) => s.notify)
  const { catalog, error: catalogError, retry } = useCatalog()
  const [picked, setPicked] = useState<string | null>(null)
  const { jobs, reload } = useJobList(api.runs)
  // Until one is picked, follow the newest run, so progress is visible after returning to this screen.
  const selected = picked ?? jobs?.[0]?.id ?? null
  const { job, error } = useJob(selected, api.run)

  // The list shows a job's status; refresh it when the followed job changes state.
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

  if (catalogError) {
    return (
      <div className="grid h-full place-items-center">
        <ErrorNote message={catalogError} onRetry={retry} />
      </div>
    )
  }
  if (!catalog) return <Spinner label="Loading the scientist" />

  return (
    <div className="flex h-full min-h-0 flex-col">
      <PageHeader title="AI Scientist" subtitle="Runs experiments, proposes equations, tests them on new data and keeps the record." />
      <div className="flex min-h-0 flex-1 gap-3 p-3 max-md:flex-col max-md:overflow-y-auto">
        <aside className="panel w-[280px] shrink-0 space-y-5 overflow-y-auto p-4 max-md:w-full max-md:overflow-visible xl:w-[320px]">
          <RunForm
            catalog={catalog}
            onStarted={(started) => {
              setPicked(started.id)
              reload()
            }}
          />
          <section>
            <h2 className="eyebrow mb-2">Investigations</h2>
            <JobList
              jobs={jobs ?? []}
              selected={selected}
              onSelect={setPicked}
              empty="No investigations yet."
              detail={(j) =>
                j.headline.ood_nrmse != null
                  ? `${j.headline.recovered ? 'recovered' : 'not recovered'} · NRMSE ${number(j.headline.ood_nrmse as number)}`
                  : new Date(j.created * 1000).toLocaleString()
              }
            />
          </section>
        </aside>

        <section className="min-w-0 flex-1 overflow-y-auto max-md:flex-none max-md:overflow-visible">
          {job ? (
            <RunView
              key={job.id}
              job={job}
              catalog={catalog}
              onCancel={() => act(() => api.cancelJob('scientist/runs', job.id))}
              onDelete={() =>
                act(async () => {
                  await api.deleteJob('scientist/runs', job.id)
                  setPicked(null)
                })
              }
            />
          ) : error ? (
            <ErrorNote message={error} />
          ) : selected ? (
            <Spinner label="Opening the investigation" />
          ) : (
            <div className="panel h-full">
              <EmptyState title="What rule is hiding here?">
                <p>
                  Choose a question on the left. The scientist will run experiments on the simulated world, fit competing
                  equations to what it measures, and try to break its own best guess with the next experiment.
                </p>
                <ol className="mt-3 space-y-1 text-left text-[12.5px]">
                  <li>1. Pick the most informative experiment from a pool (active), or a random one.</li>
                  <li>2. Test the current hypothesis on the new measurements before learning from them.</li>
                  <li>3. Refit, compare candidates with a complexity penalty, and retire the refuted one.</li>
                  <li>4. Score against the true rule, which the learner never sees.</li>
                </ol>
              </EmptyState>
            </div>
          )}
        </section>
      </div>
    </div>
  )
}

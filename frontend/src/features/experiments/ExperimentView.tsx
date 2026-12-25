/** Results of one comparison: summaries, learning curves, paired tests and every run. */
import { ComparisonTable, CurveGrid, SummaryTable } from '../../components/AggregateViews'
import { DataTable } from '../../components/charts/ChartCard'
import { ProgressBar, StatusBadge } from '../../components/jobs'
import { Button, ConfirmButton, ErrorNote } from '../../components/ui'
import { methodName, percent, title } from '../../lib/format'
import type { ExperimentJob, RunRecord, ScientistCatalog } from '../../types/research'

interface Props {
  job: ExperimentJob
  catalog: ScientistCatalog
  onCancel: () => void
  onDelete: () => void
  onRepeat: () => void
}

function runRows(runs: RunRecord[]) {
  return runs.map((r) => [
    methodName(r.method),
    title(r.strategy),
    r.seed,
    r.final.ood_nrmse as number | null,
    r.final.recovered ? 'yes' : 'no',
    // Library fits can run to dozens of terms; the exports carry them in full.
    r.expression.length > 90 ? `${r.expression.slice(0, 88)}…` : r.expression,
  ])
}
const RUN_HEADERS = ['Method', 'Selection', 'Seed', 'NRMSE unseen', 'Recovered', 'Equation']

export function ExperimentView({ job, catalog, onCancel, onDelete, onRepeat }: Props) {
  const config = job.config
  const problem = catalog.problems.find((p) => p.key === config.problem)!
  const running = job.status === 'queued' || job.status === 'running'
  const result = job.result
  const runs = result?.runs ?? job.progress.runs ?? []
  const current = job.progress.current
  const total = config.methods.length * config.strategies.length * config.seeds.length

  return (
    <div className="space-y-3">
      <div className="panel p-4">
        <div className="flex flex-wrap items-center gap-2">
          <h2 className="font-display text-[17px] leading-tight">{config.name}</h2>
          <StatusBadge status={job.status} />
          <div className="ml-auto flex flex-wrap items-center gap-2 text-[12px]">
            {result && result.runs.length > 0 && (
              <>
                <span className="text-ink-3">Report</span>
                {(['md', 'pdf', 'csv', 'json'] as const).map((f) => (
                  <a key={f} className="rounded-lg border border-line bg-raised px-2.5 py-1 font-mono text-[11px] text-ink-2 uppercase transition hover:border-accent/50 hover:text-accent" href={`/api/reports/experiment/${job.id}?format=${f}`} download>
                    {f}
                  </a>
                ))}
              </>
            )}
            {running ? (
              <Button variant="danger" onClick={onCancel}>
                Stop
              </Button>
            ) : (
              <>
                <Button variant="ghost" icon="reset" onClick={onRepeat}>
                  Run again
                </Button>
                <ConfirmButton label="Delete" confirm="Confirm delete" onConfirm={onDelete} />
              </>
            )}
          </div>
        </div>
        <p className="mt-1 text-[12px] text-ink-2">
          {problem.title} · {config.rounds} experiments of {config.samples} observations · {percent(config.noise)} noise · seeds{' '}
          {config.seeds.join(', ')}
        </p>
        {running && (
          <div className="mt-2">
            <ProgressBar
              done={job.progress.done ?? 0}
              total={total}
              label={
                current
                  ? `${methodName(current.method)}, ${current.strategy} selection, seed ${current.seed}${current.round ? `, experiment ${current.round}` : ''}`
                  : 'Waiting to start'
              }
            />
          </div>
        )}
        {job.error && (
          <div className="mt-2">
            <ErrorNote message={job.error} />
          </div>
        )}
        {job.status === 'cancelled' && result && (
          <p className="mt-2 text-[12px] text-amber">
            Stopped early: {result.runs.length} of {result.planned_runs} runs finished. The summaries cover only those.
          </p>
        )}
      </div>

      {result && result.summary.length > 0 && (
        <>
          <section className="panel p-4">
            <h3 className="mb-2 text-[13px] font-medium">Summary across seeds</h3>
            <SummaryTable summary={result.summary} />
          </section>
          <CurveGrid aggregate={result} />
          <section className="panel p-4">
            <h3 className="mb-2 text-[13px] font-medium">Active against random selection</h3>
            <ComparisonTable aggregate={result} />
          </section>
        </>
      )}

      {runs.length > 0 && (
        <section className="panel p-4">
          <h3 className="mb-2 text-[13px] font-medium">Every run</h3>
          <DataTable headers={RUN_HEADERS} rows={runRows(runs)} maxHeight={360} />
        </section>
      )}
    </div>
  )
}

/** How well the hidden rules have been recovered: committed benchmarks and your own investigations. */
import { useEffect, useState } from 'react'
import { ComparisonTable, CurveGrid, SummaryTable } from '../../components/AggregateViews'
import { DataTable } from '../../components/charts/ChartCard'
import { ErrorNote, Spinner } from '../../components/ui'
import { useJobList } from '../../hooks/useJobs'
import { methodName, title } from '../../lib/format'
import { api, errorMessage } from '../../services/api'
import type { Aggregate } from '../../types/research'

type Benchmarks = Record<string, Aggregate & { description?: string; order?: number }>

export function DiscoveryPanel() {
  const [benchmarks, setBenchmarks] = useState<Benchmarks | null>(null)
  const [error, setError] = useState<string | null>(null)
  const { jobs } = useJobList(api.runs)

  useEffect(() => {
    api.benchmarks().then(
      (value) => setBenchmarks(value as Benchmarks),
      (e) => setError(errorMessage(e)),
    )
  }, [])

  const finished = (jobs ?? []).filter((j) => j.headline.ood_nrmse != null)
  const studies = Object.entries(benchmarks ?? {}).sort(([, a], [, b]) => (a.order ?? 99) - (b.order ?? 99))

  return (
    <div className="space-y-3">
      <section className="panel p-4">
        <h3 className="mb-2 text-[13px] font-medium">Your investigations</h3>
        {finished.length ? (
          <DataTable
            maxHeight={320}
            headers={['Question', 'Method', 'Selection', 'Seed', 'NRMSE unseen', 'Term F1', 'Recovered']}
            rows={finished.map((j) => [
              title(j.config.problem),
              methodName(j.config.method),
              title(j.config.strategy),
              j.config.seed,
              j.headline.ood_nrmse as number,
              (j.headline.term_f1 as number | null) ?? null,
              j.headline.recovered ? 'yes' : 'no',
            ])}
          />
        ) : (
          <p className="text-[12px] text-ink-3">None finished yet. Start one on the Scientist screen.</p>
        )}
      </section>

      {error && <ErrorNote message={error} />}
      {!benchmarks && !error && <Spinner label="Reading benchmark results" />}
      {benchmarks && !Object.keys(benchmarks).length && (
        <p className="panel p-4 text-[12px] text-ink-3">
          No benchmark files in research/results. The command <code className="font-mono">python scripts/run_benchmark.py</code>{' '}
          creates them.
        </p>
      )}
      {studies.map(([name, aggregate]) => (
        <section key={name} className="space-y-3">
          <div className="panel p-4">
            <h3 className="text-[13px] font-medium">Benchmark: {title(name)}</h3>
            {aggregate.description && <p className="mb-2 text-[11.5px] text-ink-3">{aggregate.description}</p>}
            <SummaryTable summary={aggregate.summary} />
          </div>
          <CurveGrid aggregate={aggregate} />
          <div className="panel p-4">
            <h4 className="mb-2 text-[13px] font-medium">Active against random selection</h4>
            <ComparisonTable aggregate={aggregate} />
          </div>
        </section>
      ))}
    </div>
  )
}

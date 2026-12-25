/** Summary table, learning curves and paired tests for repeated runs (experiments and benchmarks). */
import { methodName, number, percent, STRATEGY_COLOURS, title } from '../lib/format'
import type { Aggregate, CurveRow, Spread } from '../types/research'
import { ChartCard, DataTable } from './charts/ChartCard'
import { LineChart } from './charts/LineChart'

/** Median with the interquartile range; with one run there is no spread to show. */
const spread = (s: Spread | undefined) =>
  !s || s.median === null ? 'n/a' : s.n > 1 ? `${number(s.median)} (${number(s.q1)}–${number(s.q3)})` : number(s.median)

/** Settings other than method and strategy that tell groups apart, shown only when they vary. */
function varying(rows: Aggregate['summary']) {
  const differs = (key: 'problem' | 'noise' | 'samples' | 'ablation') => new Set(rows.map((r) => r[key])).size > 1
  return (['problem', 'noise', 'samples', 'ablation'] as const).filter(differs)
}

export function SummaryTable({ summary }: { summary: Aggregate['summary'] }) {
  const extra = varying(summary)
  return (
    <>
      <DataTable
        maxHeight={420}
        headers={[...extra.map(title), 'Method', 'Selection', 'Runs', 'NRMSE unseen', 'Recovered', 'Observations to recover', 'Term F1', 'Rollout error', 'Seconds']}
        rows={summary.map((s) => [
          ...extra.map((key) => s[key]),
          methodName(s.method),
          title(s.strategy),
          s.runs,
          spread(s.metrics.ood_nrmse),
          percent(s.recovered_fraction),
          s.samples_to_recovery.n ? `${number(s.samples_to_recovery.median)} (${s.stably_recovered_runs} of ${s.runs})` : 'never',
          s.metrics.term_f1?.mean ?? null,
          spread(s.metrics.rollout_rmse),
          s.metrics.compute_seconds?.mean ?? null,
        ])}
      />
      <p className="mt-1.5 text-[11px] text-ink-3">
        Values are medians with the interquartile range in brackets. “Recovered” means the final NRMSE on unseen conditions is below 0.05.
      </p>
    </>
  )
}

function Curves({ rows, heading }: { rows: CurveRow[]; heading: string }) {
  // Strategies of one method share observation counts, except passive watching, which may hold fewer.
  const x = rows.reduce<number[]>((longest, r) => (r.n_data.length > longest.length ? r.n_data : longest), [])
  return (
    <ChartCard
      title={heading}
      note="Median NRMSE on unseen conditions; the shade spans the middle half of the seeds"
      table={{
        headers: ['Selection', 'Observations', 'Median', 'Q1', 'Q3', 'Recovered'],
        rows: rows.flatMap((r) =>
          r.n_data.map((n, i) => [title(r.strategy), n, r.ood_nrmse[i]!.median, r.ood_nrmse[i]!.q1, r.ood_nrmse[i]!.q3, percent(r.recovered_fraction[i]!)]),
        ),
      }}
    >
      <LineChart
        log
        label={`Error on unseen conditions by number of observations, ${heading}`}
        xLabel="observations"
        x={x}
        series={rows.map((r) => ({
          name: r.strategy,
          color: STRATEGY_COLOURS[r.strategy]!,
          values: x.map((_, i) => r.ood_nrmse[i]?.median ?? null),
        }))}
        bands={rows.map((r) => ({
          color: STRATEGY_COLOURS[r.strategy]!,
          low: x.map((_, i) => r.ood_nrmse[i]?.q1 ?? null),
          high: x.map((_, i) => r.ood_nrmse[i]?.q3 ?? null),
        }))}
        thresholds={[{ value: 0.05, label: 'recovered below 0.05' }]}
      />
    </ChartCard>
  )
}

/** How a chart heading words a setting that tells it apart from the others. */
function setting(key: ReturnType<typeof varying>[number], row: CurveRow): string {
  if (key === 'problem') return title(row.problem)
  if (key === 'noise') return `${percent(row.noise)} noise`
  if (key === 'samples') return `${row.samples} per experiment`
  return row.ablation === 'none' ? 'complete' : row.ablation
}

/** One chart for each method (and each other setting that varies), strategies as its lines. */
export function CurveGrid({ aggregate }: { aggregate: Aggregate }) {
  const extra = varying(aggregate.summary)
  const groups = new Map<string, CurveRow[]>()
  for (const curve of aggregate.curves) {
    const heading = [methodName(curve.method), ...extra.map((k) => setting(k, curve))].join(' · ')
    groups.set(heading, [...(groups.get(heading) ?? []), curve])
  }
  return (
    <div className="grid gap-3 xl:grid-cols-2">
      {[...groups].map(([heading, rows]) => (
        <Curves key={heading} heading={heading} rows={rows} />
      ))}
    </div>
  )
}

export function ComparisonTable({ aggregate }: { aggregate: Aggregate }) {
  const extra = varying(aggregate.summary)
  if (!aggregate.comparisons.length) {
    return <p className="text-[12px] text-ink-3">Include both the active and the random strategy to compare them.</p>
  }
  return (
    <>
      <DataTable
        maxHeight={420}
        headers={[...extra.map(title), 'Method', 'Seed pairs', 'Active better at end', 'Final error ratio', 'p (end)', 'Active better over curve', 'p (curve)']}
        rows={aggregate.comparisons.map((c) => [
          ...extra.map((key) => c[key]),
          methodName(c.method),
          c.pairs,
          `${c.active_wins_final} of ${c.pairs}`,
          `${number(10 ** c.median_log10_ratio_final)}×`,
          c.p_final === null ? 'too few pairs' : number(c.p_final),
          `${c.active_wins_curve} of ${c.pairs}`,
          c.p_curve === null ? 'too few pairs' : number(c.p_curve),
        ])}
      />
      <p className="mt-1.5 text-[11px] text-ink-3">
        Each pair shares a seed. A ratio below 1 means active selection ended with less error. “Over curve” compares the average
        log error across all experiments, so reaching a good law early counts. The Wilcoxon signed-rank p-value needs at least six
        pairs; a large p-value means the difference could easily be chance.
      </p>
    </>
  )
}

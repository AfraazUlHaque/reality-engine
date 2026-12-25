/** A head-less trial: how the variants differed across seeds. */
import { ChartCard, DataTable } from '../../components/charts/ChartCard'
import { LineChart } from '../../components/charts/LineChart'
import { ProgressBar, StatusBadge } from '../../components/jobs'
import { Button, ConfirmButton, ErrorNote } from '../../components/ui'
import { integer, number, title } from '../../lib/format'
import type { TrialJob, TrialVariantResult } from '../../types/research'
import { describeChanges } from './variants'

const colour = (index: number) => `var(--series-${(index % 8) + 1})`

const SERIES: Array<[key: string, heading: string]> = [
  ['population', 'Population'],
  ['species', 'Living species'],
  ['morph_diversity', 'Morphological diversity'],
  ['behaviour_diversity', 'Behavioural diversity'],
  ['mean_energy', 'Mean stored energy'],
  ['mean_resource', 'Resources'],
]

const METRICS: Array<[key: string, heading: string]> = [
  ['population_mean', 'Population, second half'],
  ['population_cv', 'Population variability (CV)'],
  ['species_final', 'Species at the end'],
  ['shannon', 'Species diversity (Shannon)'],
  ['morph_diversity', 'Morphological diversity'],
  ['behaviour_diversity', 'Behavioural diversity'],
  ['energy_efficiency', 'Energy gained ÷ spent'],
  ['max_generation', 'Deepest generation'],
  ['births', 'Births'],
  ['deaths', 'Deaths'],
  ['median_lifespan', 'Median lifespan (ticks)'],
  ['regeneration_success', 'Wounded that regrew'],
  ['regeneration_ticks', 'Ticks to regrow (median)'],
]

const spread = (variant: TrialVariantResult, key: string) => {
  const m = variant.metrics?.[key]
  if (!m || m.mean === null) return 'no data'
  return m.std ? `${number(m.mean)} ± ${number(m.std)}` : number(m.mean)
}

export function TrialResults({ job, onCancel, onDelete }: { job: TrialJob; onCancel: () => void; onDelete: () => void }) {
  const { config, result, progress } = job
  const running = job.status === 'queued' || job.status === 'running'
  const measured = result?.variants.filter((v) => v.series) ?? []
  const x = measured[0]?.steps ?? []
  const total = config.variants.length * config.seeds.length

  return (
    <div className="space-y-3">
      <div className="panel p-4">
        <div className="flex flex-wrap items-center gap-2">
          <h2 className="font-display text-[17px] leading-tight">{config.name}</h2>
          <StatusBadge status={job.status} />
          <div className="ml-auto flex flex-wrap items-center gap-2 text-[12px]">
            {measured.length > 0 && (
              <>
                <span className="text-ink-3">Report</span>
                {(['md', 'pdf', 'csv', 'json'] as const).map((f) => (
                  <a key={f} className="rounded-lg border border-line bg-raised px-2.5 py-1 font-mono text-[11px] text-ink-2 uppercase transition hover:border-accent/50 hover:text-accent" href={`/api/reports/trial/${job.id}?format=${f}`} download>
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
              <ConfirmButton label="Delete" confirm="Confirm delete" onConfirm={onDelete} />
            )}
          </div>
        </div>
        <p className="mt-1 text-[12px] text-ink-2">
          {config.variants.length} variants × {config.seeds.length} seeds ({config.seeds.join(', ')}), {integer(config.ticks)} ticks
          per universe
        </p>
        {running && (
          <div className="mt-2">
            <ProgressBar
              done={progress.done ?? 0}
              total={total}
              label={
                progress.current
                  ? `${progress.current.variant}, seed ${progress.current.seed}, tick ${integer(progress.current.tick)}`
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
            Stopped early: {result.completed_universes} of {result.planned_universes} universes finished.
          </p>
        )}
      </div>

      {measured.length > 0 && (
        <>
          <section className="panel p-4">
            <h3 className="text-[13px] font-medium">Outcomes, mean ± standard deviation over seeds</h3>
            <p className="mb-2 text-[11.5px] text-ink-3">
              Differences smaller than the spread between seeds should not be read as an effect of the rule change.
            </p>
            <DataTable
              maxHeight={520}
              headers={['Measure', ...measured.map((v) => v.label)]}
              rows={[
                ...METRICS.filter(([key]) => measured.some((v) => v.metrics?.[key]?.mean != null)).map(
                  ([key, heading]) => [heading, ...measured.map((v) => spread(v, key))],
                ),
                ['Extinct universes', ...measured.map((v) => `${v.extinctions} of ${v.universes.length}`)],
                ['Changes', ...measured.map((v) => describeChanges(v.changes))],
              ]}
            />
          </section>
          <div className="grid gap-3 lg:grid-cols-2">
            {SERIES.map(([key, heading]) => (
              <ChartCard
                key={key}
                title={heading}
                note={config.seeds.length > 1 ? 'Line: mean over seeds. Band: lowest to highest.' : 'One seed'}
                table={{
                  headers: ['Tick', ...measured.map((v) => v.label)],
                  rows: x.map((tick, i) => [tick, ...measured.map((v) => v.series![key]?.mean[i] ?? null)]),
                }}
              >
                <LineChart
                  zero
                  height={160}
                  label={`${title(key)} for each variant`}
                  xLabel="tick"
                  x={x}
                  series={measured.map((v, i) => ({ name: v.label, color: colour(i), values: v.series![key]?.mean ?? [] }))}
                  bands={
                    config.seeds.length > 1
                      ? measured.map((v, i) => ({ color: colour(i), low: v.series![key]!.low, high: v.series![key]!.high }))
                      : []
                  }
                />
              </ChartCard>
            ))}
          </div>
        </>
      )}
    </div>
  )
}

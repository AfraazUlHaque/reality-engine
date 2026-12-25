/** One investigation: the leading hypothesis, the evidence for it and what it replaced. */
import { useState } from 'react'
import { ChartCard, DataTable } from '../../components/charts/ChartCard'
import { BarList } from '../../components/charts/BarList'
import { LineChart } from '../../components/charts/LineChart'
import { ScatterChart } from '../../components/charts/ScatterChart'
import { Equation } from '../../components/Equation'
import { ProgressBar, StatusBadge } from '../../components/jobs'
import { Badge, Button, ConfirmButton, ErrorNote, Stat } from '../../components/ui'
import { integer, number, percent, title } from '../../lib/format'
import type { RunJob, RunResult, ScientistCatalog } from '../../types/research'

interface Props {
  job: RunJob
  catalog: ScientistCatalog
  onCancel: () => void
  onDelete: () => void
}

const LEVELS = [50, 80, 90, 95]

export function RunView({ job, catalog, onCancel, onDelete }: Props) {
  const [revealed, setRevealed] = useState(false)
  const config = job.config
  const problem = catalog.problems.find((p) => p.key === config.problem)!
  const running = job.status === 'queued' || job.status === 'running'
  // While running the server sends partial results in the same shape.
  const data: Partial<RunResult> = job.result ?? job.progress
  const rounds = data.rounds ?? []
  const latest = rounds.at(-1)
  const evaluation = job.result?.final ?? latest?.evaluation

  return (
    <div className="space-y-3">
      <div className="panel p-4">
        <div className="flex flex-wrap items-center gap-2.5">
          <h2 className="font-display text-[17px] leading-tight">{problem.title}</h2>
          <StatusBadge status={job.status} />
          <div className="ml-auto flex items-center gap-2 text-[12px]">
            {!running && job.result && (
              <>
                <span className="text-ink-3">Report</span>
                {(['md', 'pdf', 'csv', 'json'] as const).map((f) => (
                  <a key={f} className="rounded-lg border border-line bg-raised px-2.5 py-1 font-mono text-[11px] text-ink-2 uppercase transition hover:border-accent/50 hover:text-accent" href={`/api/reports/run/${job.id}?format=${f}`} download>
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
          {title(config.method)} · {config.strategy} selection · {config.rounds} experiments of {config.samples} observations ·{' '}
          {percent(config.noise)} noise · seed {config.seed}
          {config.universe ? ` · rules of “${config.universe.name}”` : ''}
        </p>
        {running && (
          <div className="mt-2">
            <ProgressBar
              done={rounds.length}
              total={config.rounds}
              label={job.status === 'queued' ? 'Waiting for the previous job' : rounds.length ? 'Running experiments and revising' : 'Preparing experiments'}
            />
          </div>
        )}
        {job.error && (
          <div className="mt-2">
            <ErrorNote message={job.error} />
          </div>
        )}
      </div>

      {latest && evaluation && (
        <>
          <section className="panel p-4">
            <div className="flex flex-wrap items-center gap-2">
              <h3 className="eyebrow mr-1">
                {running ? 'Current hypothesis' : 'Leading hypothesis'}
              </h3>
              <Badge>{latest.leader.source}</Badge>
              {evaluation.recovered ? (
                <Badge tone="good">Rule recovered: NRMSE {number(evaluation.ood_nrmse)} on unseen conditions</Badge>
              ) : (
                <Badge tone="warn">
                  {evaluation.term_f1 === 1 ? 'Right terms, not precise enough' : 'Not yet recovered'}: NRMSE{' '}
                  {number(evaluation.ood_nrmse)} on unseen conditions, limit 0.05
                </Badge>
              )}
            </div>
            <div className="mt-3 border-y border-line py-3 text-[15px] leading-loose">
              <Equation latex={latest.leader.latex} text={latest.leader.expression} />
            </div>
            <div className="mt-2 flex flex-wrap items-center gap-2">
              <Button variant="ghost" icon="eye" onClick={() => setRevealed((v) => !v)}>
                {revealed ? 'Hide the true rule' : 'Reveal the true rule'}
              </Button>
              {revealed && (
                <span className="rounded-lg border border-violet/40 bg-violet/10 px-3 py-1">
                  <Equation latex={problem.truth_latex} />
                </span>
              )}
            </div>
            <div className="mt-4 grid grid-cols-2 gap-x-4 gap-y-4 border-t border-line pt-4 sm:grid-cols-3 xl:grid-cols-6">
              <Stat label="Observations" value={<span className="num">{integer(latest.n_data)}</span>} />
              <Stat label="Error, familiar" value={<span className="num">{number(evaluation.id_rmse)}</span>} hint="RMSE on new experiments inside the training ranges" />
              <Stat label="Error, unseen" value={<span className="num">{number(evaluation.ood_rmse)}</span>} hint="RMSE under conditions never used for fitting" />
              <Stat label="Term F1" value={<span className="num">{evaluation.term_f1 === null ? 'n/a' : number(evaluation.term_f1)}</span>} hint="Overlap between the discovered terms and the true ones" />
              <Stat label="Coefficient error" value={<span className="num">{evaluation.coefficient_error === null ? 'n/a' : percent(evaluation.coefficient_error, 1)}</span>} hint="Median relative error of the multiplying coefficients; constants inside exponentials or fractions are not counted" />
              <Stat label="Calibration error" value={<span className="num">{number(evaluation.calibration_error)}</span>} hint="Gap between stated and actual coverage of the uncertainty" />
            </div>
            {job.result?.final && (
              <p className="mt-2 text-[11.5px] text-ink-3">
                Long-horizon rollout error {number(job.result.final.rollout_rmse)} · computed in {number(job.result.final.compute_seconds)} s
              </p>
            )}
          </section>

          <div className="grid gap-3 xl:grid-cols-2">
            <ChartCard
              title="Error on unseen conditions"
              note="NRMSE against the number of observations; lower is better"
              table={{ headers: ['Observations', 'NRMSE', 'Term F1'], rows: rounds.map((r) => [r.n_data, r.evaluation.ood_nrmse, r.evaluation.term_f1]) }}
            >
              <LineChart
                log
                label="Out-of-distribution error by number of observations"
                xLabel="observations"
                x={rounds.map((r) => r.n_data)}
                series={[{ name: 'NRMSE', color: 'var(--series-1)', values: rounds.map((r) => r.evaluation.ood_nrmse) }]}
                thresholds={[{ value: 0.05, label: 'recovered below 0.05' }]}
              />
            </ChartCard>

            <ChartCard
              title="Surprise at each new experiment"
              note="Error of the previous hypothesis on fresh data, relative to its fitted error"
              table={{
                headers: ['Experiment', 'Error', 'Surprise'],
                rows: rounds.filter((r) => r.prior_test).map((r) => [r.round, r.prior_test!.rmse, r.prior_test!.surprise]),
              }}
            >
              <LineChart
                log
                label="Surprise by experiment"
                xLabel="experiment"
                x={rounds.filter((r) => r.prior_test).map((r) => r.round)}
                series={[{ name: 'surprise', color: 'var(--series-2)', values: rounds.filter((r) => r.prior_test).map((r) => r.prior_test!.surprise) }]}
                thresholds={[{ value: 2, label: 'refutes above 2×' }]}
              />
            </ChartCard>

            {job.result?.predictions && (
              <ChartCard
                title="Predicted against observed"
                note="Each point is one measurement; on the dashed line, prediction equals observation"
                table={{
                  headers: ['Set', 'Observed', 'Predicted', 'Uncertainty'],
                  rows: (['id', 'ood'] as const).flatMap((set) => {
                    const sample = job.result!.predictions![set]
                    return sample.observed.slice(0, 60).map((o, i) => [set === 'id' ? 'familiar' : 'unseen', o, sample.predicted[i]!, sample.std[i]!])
                  }),
                }}
              >
                <ScatterChart
                  diagonal
                  label="Predicted against observed values"
                  xLabel="observed"
                  yLabel="predicted"
                  groups={[
                    { name: 'familiar conditions', color: 'var(--series-1)', x: job.result.predictions.id.observed, y: job.result.predictions.id.predicted },
                    { name: 'unseen conditions', color: 'var(--series-2)', x: job.result.predictions.ood.observed, y: job.result.predictions.ood.predicted },
                  ]}
                />
              </ChartCard>
            )}

            <ChartCard
              title="Is the uncertainty honest?"
              note="Share of fresh observations inside each predictive interval"
              table={{ headers: ['Stated', 'Actual'], rows: LEVELS.map((l) => [`${l}%`, percent(evaluation.coverage[String(l)]!, 1)]) }}
            >
              <LineChart
                zero
                label="Calibration of predictive intervals"
                xLabel="stated coverage (%)"
                x={LEVELS}
                format={(v) => `${Math.round(v)}%`}
                series={[
                  { name: 'actual', color: 'var(--series-1)', values: LEVELS.map((l) => evaluation.coverage[String(l)]! * 100) },
                  { name: 'ideal', color: 'var(--color-ink-3)', values: LEVELS },
                ]}
              />
            </ChartCard>

            {!!job.result?.coefficients?.length && (
              // The terms have different units, so this is a table rather than marks on one shared axis.
              <ChartCard
                title="Coefficients of the leading model"
                note="Value and 95% bootstrap interval; exponentials are measured from 1, as in the true rule"
              >
                <DataTable
                  headers={['Term', 'Value', 'Interval', 'Inner constant', ...(revealed ? ['True value'] : [])]}
                  rows={job.result.coefficients.map((c) => [
                    c.term,
                    c.value,
                    `${number(c.low)} to ${number(c.high)}`,
                    c.thetas.map((t) => number(t)).join(', ') || '—',
                    ...(revealed ? [problem.truth_terms[c.term] ?? 'not a true term'] : []),
                  ])}
                />
              </ChartCard>
            )}

            {job.result?.inclusion && (
              <ChartCard title="Which terms survive resampling?" note="Share of the SINDy ensemble that keeps each term">
                <BarList
                  max={1}
                  format={(v) => percent(v)}
                  rows={Object.entries(job.result.inclusion)
                    .sort((a, b) => b[1] - a[1])
                    .slice(0, 12)
                    .map(([label, value]) => ({ label, value }))}
                />
              </ChartCard>
            )}
          </div>

          {!!data.candidates?.length && (
            <section className="panel p-4">
              <h3 className="mb-2 text-[13px] font-medium">Competing hypotheses</h3>
              <ol>
                {data.candidates.map((c, i) => (
                  <li key={i} className="border-b border-line py-2 first:pt-0">
                    <div className="overflow-x-auto overflow-y-hidden py-0.5 text-[13px]">
                      <Equation latex={c.latex} text={c.expression} />
                    </div>
                    <div className="text-[11.5px] text-ink-3 num">
                      <span className="text-ink-2">{c.source}</span> · RMSE {number(c.rmse)} · BIC {integer(c.bic)} · size{' '}
                      {c.complexity} · weight {percent(c.weight)}
                    </div>
                  </li>
                ))}
              </ol>
              <p className="mt-1.5 text-[11px] text-ink-3">
                The leader is the simplest hypothesis whose BIC is within 6 of the best. BIC penalises every extra term.
              </p>
            </section>
          )}

          <section className="panel p-4">
            <h3 className="mb-2 text-[13px] font-medium">Refuted hypotheses</h3>
            {data.retired?.length ? (
              <ul className="space-y-2">
                {data.retired.map((h, i) => (
                  <li key={i} className="border-l-2 border-rose/60 pl-2.5">
                    <Equation latex={h.latex} text={h.expression} />
                    <div className="text-[11.5px] text-ink-3">
                      Held after experiment {h.round}; {h.reason}
                    </div>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="text-[12px] text-ink-3">
                None so far. A hypothesis is listed here when a new experiment contradicts it and it is replaced.
              </p>
            )}
          </section>

          <section className="panel p-4">
            <h3 className="mb-2 text-[13px] font-medium">Experiment history</h3>
            <DataTable
              headers={['#', 'Kind', 'Conditions', 'Expected information', 'Surprise', 'Data']}
              rows={rounds.map((r) => [
                r.round,
                r.experiment.kind,
                Object.entries(r.experiment.condition)
                  .map(([k, v]) => `${k} ${number(v)}`)
                  .join(', ') || 'undisturbed',
                r.experiment.gain === null ? '—' : number(r.experiment.gain),
                r.prior_test ? `${number(r.prior_test.surprise)}×` : '—',
                r.n_data,
              ])}
            />
          </section>
        </>
      )}

      {!latest && !running && !job.error && <p className="p-3 text-[13px] text-ink-3">This run stopped before its first experiment.</p>}
    </div>
  )
}

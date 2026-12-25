/** Shapes of the scientist, experiment and multiverse endpoints. */
import type { Stats, UniverseDetail } from './api'

export type JobStatus = 'queued' | 'running' | 'done' | 'error' | 'cancelled'

export interface Job<Result, Progress = Record<string, never>, Config = Record<string, unknown>> {
  id: string
  kind: 'run' | 'experiment' | 'trial'
  title: string
  config: Config
  status: JobStatus
  created: number
  finished: number | null
  error: string | null
  progress: Partial<Progress>
  result: Result | null
}

export interface JobSummary<Config = Record<string, unknown>> {
  id: string
  title: string
  config: Config
  status: JobStatus
  created: number
  finished: number | null
  error: string | null
  headline: Record<string, number | boolean | string | null>
}

// ------------------------------------------------------------------ scientist

export interface ScientistCatalog {
  methods: Record<string, string>
  strategies: Record<string, string>
  laws: Array<{ name: string; default: number; min: number; max: number }>
  problems: Array<{
    key: string
    title: string
    summary: string
    variables: Array<{ name: string; latex: string; label: string }>
    target: { name: string; latex: string; label: string }
    factors: Array<{ name: string; low: number; high: number; ood_low: number | null; ood_high: number | null; label: string }>
    truth_latex: string
    truth_terms: Record<string, number>
  }>
}

export interface Hypothesis {
  source: string
  expression: string
  latex: string
  rmse: number
  bic: number
  complexity: number
  weight: number
}

export interface Evaluation {
  train_rmse: number
  id_rmse: number
  ood_rmse: number
  ood_nrmse: number
  complexity: number
  recovered: boolean
  variable_f1: number
  coefficient_error: number | null
  term_precision: number | null
  term_recall: number | null
  term_f1: number | null
  coverage: Record<string, number>
  calibration_error: number
}

export interface DiscoveryRound {
  round: number
  experiment: { kind: 'observation' | 'intervention'; id?: number; condition: Record<string, number>; gain: number | null }
  prior_test?: { rmse: number; surprise: number }
  n_data: number
  leader: Hypothesis
  evaluation: Evaluation
  seconds: number
}

export type Refuted = Hypothesis & { round: number; reason: string }

export interface PredictionSample {
  observed: number[]
  predicted: number[]
  std: number[]
  ensemble_mean: number[]
}

export interface RunConfig {
  problem: string
  method: string
  strategy: string
  rounds: number
  samples: number
  noise: number
  seed: number
  neural: boolean
  motifs: boolean
  genetic: boolean
  laws: Record<string, number>
  universe?: { id: string; name: string } | null
}

export interface RunProgress {
  round: number
  rounds: DiscoveryRound[]
  candidates: Hypothesis[]
  retired: Refuted[]
}

export interface RunResult {
  rounds: DiscoveryRound[]
  candidates: Hypothesis[]
  retired: Refuted[]
  cancelled: boolean
  final?: Evaluation & { rollout_rmse: number; compute_seconds: number }
  predictions?: { training: PredictionSample; id: PredictionSample; ood: PredictionSample }
  coefficients?: Array<{ term: string; value: number; low: number; high: number; thetas: number[] }>
  inclusion?: Record<string, number> | null
}

export type RunJob = Job<RunResult, RunProgress, RunConfig>

// ------------------------------------------------------------------ experiments

export interface ExperimentConfig {
  name: string
  problem: string
  methods: string[]
  strategies: string[]
  rounds: number
  samples: number
  noise: number
  seeds: number[]
  pool_size: number
  neural: boolean
  motifs: boolean
  genetic: boolean
  laws: Record<string, number>
}

export interface Spread {
  n: number
  mean: number | null
  std: number | null
  median: number | null
  q1: number | null
  q3: number | null
}

export interface GroupKey {
  problem: string
  method: string
  strategy: string
  noise: number
  samples: number
  ablation: string
}

export type SummaryRow = GroupKey & {
  runs: number
  metrics: Record<string, Spread>
  recovered_fraction: number
  stably_recovered_runs: number
  samples_to_recovery: Spread
}

export type CurveRow = GroupKey & {
  n_data: number[]
  id_rmse: Spread[]
  ood_rmse: Spread[]
  ood_nrmse: Spread[]
  term_f1: Spread[]
  recovered_fraction: number[]
}

export type Comparison = Omit<GroupKey, 'strategy'> & {
  metric: string
  pairs: number
  active_wins_final: number
  median_log10_ratio_final: number
  p_final: number | null
  active_wins_curve: number
  median_log10_difference_curve: number
  p_curve: number | null
}

export interface RunRecord {
  problem: string
  method: string
  strategy: string
  seed: number
  noise: number
  ablation: string
  expression: string
  final: Record<string, number | boolean | null>
}

export interface Aggregate {
  summary: SummaryRow[]
  curves: CurveRow[]
  comparisons: Comparison[]
}

export type ExperimentResult = Aggregate & { config: ExperimentConfig; planned_runs: number; runs: RunRecord[] }

export interface ExperimentProgress {
  done: number
  total: number
  current: { method: string; strategy: string; seed: number; round?: number }
  runs: RunRecord[]
}

export type ExperimentJob = Job<ExperimentResult, ExperimentProgress, ExperimentConfig>

// ------------------------------------------------------------------ multiverse

export interface Variant {
  label: string
  changes: Record<string, unknown>
}

export interface MultiverseMember extends UniverseDetail {
  variant: Variant
  stats?: Stats
  totals?: Record<string, number>
}

export interface Multiverse {
  id: string
  name: string
  from_universe: string | null
  members: MultiverseMember[]
}

export interface MultiverseHistory {
  id: string
  label: string
  step: number
  history: Record<string, number[]>
  totals: Record<string, number>
}

export interface TrialConfig {
  name: string
  preset: string
  overrides: Record<string, unknown>
  variants: Variant[]
  seeds: number[]
  ticks: number
  regeneration_assay: boolean
}

export interface TrialVariantResult extends Variant {
  universes: Array<{ seed: number; metrics: Record<string, number | boolean | null> }>
  metrics?: Record<string, { mean: number | null; std: number | null }>
  extinctions?: number
  steps?: number[]
  series?: Record<string, { mean: number[]; low: number[]; high: number[] }>
}

export interface TrialResult {
  config: TrialConfig
  planned_universes: number
  completed_universes: number
  variants: TrialVariantResult[]
}

export interface TrialProgress {
  done: number
  total: number
  current: { variant: string; seed: number; tick: number }
}

export type TrialJob = Job<TrialResult, TrialProgress, TrialConfig>

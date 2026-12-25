import type {
  Analytics,
  Meta,
  OrganismDetail,
  UniverseDetail,
  UniverseSummary,
} from '../types/api'
import type { CellRulePayload } from '../lib/nca'
import type {
  Aggregate,
  ExperimentConfig,
  ExperimentJob,
  JobSummary,
  Multiverse,
  MultiverseHistory,
  RunConfig,
  RunJob,
  ScientistCatalog,
  TrialConfig,
  TrialJob,
  Variant,
} from '../types/research'

export class ApiError extends Error {
  readonly status: number

  constructor(message: string, status: number) {
    super(message)
    this.name = 'ApiError'
    this.status = status
  }
}

const UNREACHABLE = 'Cannot reach the Reality Engine server. It may still be starting.'

export const isUnreachable = (error: unknown) => error instanceof ApiError && error.status === 0

export const errorMessage = (error: unknown) =>
  error instanceof Error ? error.message : String(error)

function describe(detail: unknown): string {
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail)) {
    return detail
      .map((d: { loc?: unknown[]; msg?: string }) => `${(d.loc ?? []).slice(1).join('.')}: ${d.msg}`)
      .join('; ')
  }
  return JSON.stringify(detail)
}

export async function request<T>(
  method: string,
  path: string,
  body?: unknown,
  signal?: AbortSignal,
): Promise<T> {
  let response: Response
  try {
    response = await fetch(path, {
      method,
      signal,
      headers: body === undefined ? undefined : { 'Content-Type': 'application/json' },
      body: body === undefined ? undefined : JSON.stringify(body),
    })
  } catch (error) {
    if (error instanceof Error && error.name === 'AbortError') throw error
    throw new ApiError(UNREACHABLE, 0)
  }
  if (!response.ok) {
    let detail: string = response.statusText
    try {
      const data = (await response.json()) as { detail?: unknown }
      detail = describe(data.detail ?? data)
    } catch {
      // Not JSON.  The dev proxy answers this way when nothing is listening behind it.
      if (response.status >= 500) throw new ApiError(UNREACHABLE, 0)
    }
    throw new ApiError(detail, response.status)
  }
  if (response.status === 204) return undefined as T
  return (await response.json()) as T
}

export interface Intervention {
  kind: string
  x?: number
  y?: number
  radius?: number
  organism_id?: number
  archetype?: string
}

export const api = {
  meta: () => request<Meta>('GET', '/api/meta'),
  universes: () => request<UniverseSummary[]>('GET', '/api/universes'),
  createUniverse: (body: Record<string, unknown>) =>
    request<UniverseDetail>('POST', '/api/universes', body),
  universe: (id: string) => request<UniverseDetail>('GET', `/api/universes/${id}`),
  deleteUniverse: (id: string) => request<void>('DELETE', `/api/universes/${id}`),
  control: (id: string, body: { action: string; speed?: number; ticks?: number }) =>
    request<UniverseSummary>('POST', `/api/universes/${id}/control`, body),
  reset: (id: string) => request<UniverseDetail>('POST', `/api/universes/${id}/reset`),
  setParams: (id: string, changes: Record<string, unknown>) =>
    request<UniverseDetail>('PATCH', `/api/universes/${id}/params`, { changes }),
  intervene: (id: string, body: Intervention) =>
    request<{ kind: string; affected: number }>('POST', `/api/universes/${id}/intervene`, body),
  organism: (id: string, organism: number, signal?: AbortSignal) =>
    request<OrganismDetail>('GET', `/api/universes/${id}/organisms/${organism}`, undefined, signal),
  analytics: (id: string, points = 300) =>
    request<Analytics>('GET', `/api/universes/${id}/analytics?points=${points}`),

  catalog: () => request<ScientistCatalog>('GET', '/api/scientist/catalog'),
  runs: () => request<Array<JobSummary<RunConfig>>>('GET', '/api/scientist/runs'),
  run: (id: string) => request<RunJob>('GET', `/api/scientist/runs/${id}`),
  startRun: (body: Omit<RunConfig, 'universe'> & { universe_id?: string }) =>
    request<RunJob>('POST', '/api/scientist/runs', body),

  experiments: () => request<Array<JobSummary<ExperimentConfig>>>('GET', '/api/experiments'),
  experiment: (id: string) => request<ExperimentJob>('GET', `/api/experiments/${id}`),
  startExperiment: (body: ExperimentConfig) => request<ExperimentJob>('POST', '/api/experiments', body),
  configs: () => request<Array<{ id: string; config: ExperimentConfig }>>('GET', '/api/configs'),
  saveConfig: (body: ExperimentConfig) => request<{ id: string }>('POST', '/api/configs', body),
  deleteConfig: (id: string) => request<void>('DELETE', `/api/configs/${id}`),
  benchmarks: () => request<Record<string, Aggregate & Record<string, unknown>>>('GET', '/api/results'),

  cells: () => request<CellRulePayload>('GET', '/api/cells'),

  multiverses: () => request<Multiverse[]>('GET', '/api/multiverse'),
  createMultiverse: (body: { name: string; preset?: string; from_universe?: string; variants: Variant[] }) =>
    request<Multiverse>('POST', '/api/multiverse', body),
  multiverseControl: (id: string, body: { action: string; speed?: number }) =>
    request<Multiverse>('POST', `/api/multiverse/${id}/control`, body),
  multiverseHistory: (id: string) => request<MultiverseHistory[]>('GET', `/api/multiverse/${id}/history?points=200`),
  deleteMultiverse: (id: string) => request<void>('DELETE', `/api/multiverse/${id}`),
  trials: () => request<Array<JobSummary<TrialConfig>>>('GET', '/api/multiverse/trials'),
  trial: (id: string) => request<TrialJob>('GET', `/api/multiverse/trials/${id}`),
  startTrial: (body: TrialConfig) => request<TrialJob>('POST', '/api/multiverse/trials', body),

  cancelJob: (path: JobPath, id: string) => request<unknown>('POST', `/api/${path}/${id}/cancel`),
  deleteJob: (path: JobPath, id: string) => request<void>('DELETE', `/api/${path}/${id}`),
}

export type JobPath = 'scientist/runs' | 'experiments' | 'multiverse/trials'

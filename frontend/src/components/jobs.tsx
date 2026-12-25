/** Pieces shared by everything that runs in the background on the server. */
import type { ReactNode } from 'react'
import type { JobSummary, JobStatus } from '../types/research'
import { Badge } from './ui'

const TONE = { queued: 'neutral', running: 'accent', done: 'good', error: 'bad', cancelled: 'warn' } as const

export function StatusBadge({ status }: { status: JobStatus }) {
  return <Badge tone={TONE[status]}>{status}</Badge>
}

export function ProgressBar({ done, total, label }: { done: number; total: number; label: string }) {
  const share = total ? Math.min(1, done / total) : 0
  return (
    <div>
      <div className="flex justify-between text-[11.5px] text-ink-2">
        <span>{label}</span>
        <span className="num">
          {done} of {total}
        </span>
      </div>
      <div role="progressbar" aria-label={label} aria-valuemin={0} aria-valuemax={total} aria-valuenow={done} className="mt-1 h-1.5 overflow-hidden rounded-full bg-accent/15">
        <div className="h-full rounded-full bg-accent transition-[width] duration-500" style={{ width: `${share * 100}%` }} />
      </div>
    </div>
  )
}

export function JobList<Config>({
  jobs,
  selected,
  onSelect,
  detail,
  empty,
}: {
  jobs: Array<JobSummary<Config>>
  selected: string | null
  onSelect: (id: string) => void
  detail: (job: JobSummary<Config>) => ReactNode
  empty: string
}) {
  if (!jobs.length) return <p className="px-1 py-2 text-[12px] text-ink-3">{empty}</p>
  return (
    <ul className="space-y-1.5">
      {jobs.map((job) => (
        <li key={job.id}>
          <button
            type="button"
            onClick={() => onSelect(job.id)}
            aria-current={job.id === selected}
            className={`w-full cursor-pointer rounded-xl border px-3 py-2.5 text-left transition ${
              job.id === selected ? 'border-accent/50 bg-accent/10' : 'border-line bg-white/[0.02] hover:border-line-strong hover:bg-white/[0.05]'
            }`}
          >
            <span className="flex items-center justify-between gap-2">
              <span className="truncate text-[13px] font-medium text-ink">{job.title}</span>
              <StatusBadge status={job.status} />
            </span>
            <span className="mt-0.5 block text-[11px] text-ink-3 num">{detail(job)}</span>
          </button>
        </li>
      ))}
    </ul>
  )
}

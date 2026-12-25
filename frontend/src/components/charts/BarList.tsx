/** Horizontal bars, or dot-and-whisker intervals, one row per item. */
import { number } from '../../lib/format'
import { extent } from './scale'

export interface BarRow {
  label: string
  value: number | null
  low?: number | null
  high?: number | null
  color?: string
  note?: string
}

export function BarList({
  rows,
  interval = false,
  log = false,
  format = (v) => number(v),
  max,
}: {
  rows: BarRow[]
  interval?: boolean
  log?: boolean
  format?: (v: number) => string
  max?: number
}) {
  const toScale = (v: number) => (log ? Math.log10(Math.max(v, 1e-12)) : v)
  const values = rows.flatMap((r) => [r.value, r.low, r.high]).filter((v): v is number => v != null && Number.isFinite(v))
  let [low, high] = extent(values.map(toScale)) ?? [0, 1]
  if (!log) {
    low = Math.min(low, 0)
    high = max ?? Math.max(high, 0)
  } else {
    low -= 0.3
    high += 0.1
  }
  const span = high - low || 1
  const share = (v: number) => `${(Math.min(1, Math.max(0, (toScale(v) - low) / span)) * 100).toFixed(2)}%`
  const zero = log ? '0%' : `${(((0 - low) / span) * 100).toFixed(2)}%`

  return (
    <ul className="space-y-1.5">
      {rows.map((row) => (
        <li key={row.label} className="grid grid-cols-[minmax(0,9rem)_1fr_4.5rem] items-center gap-2 text-[12px]" title={row.note}>
          <span className="truncate text-ink-2">{row.label}</span>
          <span className="relative h-3.5">
            {!log && <span className="absolute inset-y-0 w-px bg-line-strong" style={{ left: zero }} />}
            {row.value == null ? null : interval ? (
              <>
                {row.low != null && row.high != null && (
                  <span
                    className="absolute top-1/2 h-0.5 -translate-y-1/2 rounded"
                    style={{ left: share(row.low), width: `calc(${share(row.high)} - ${share(row.low)})`, background: row.color ?? 'var(--series-1)', opacity: 0.55 }}
                  />
                )}
                <span
                  className="absolute top-1/2 size-2.5 -translate-x-1/2 -translate-y-1/2 rounded-full ring-2 ring-surface"
                  style={{ left: share(row.value), background: row.color ?? 'var(--series-1)' }}
                />
              </>
            ) : (
              <span
                className="absolute top-0.5 h-2.5 rounded-r-[4px]"
                style={{
                  left: row.value >= 0 || log ? zero : share(row.value),
                  width: log ? share(row.value) : `${(Math.abs(row.value) / span) * 100}%`,
                  background: row.color ?? 'var(--series-1)',
                }}
              />
            )}
          </span>
          <span className="text-right text-ink num">{row.value == null ? 'n/a' : format(row.value)}</span>
        </li>
      ))}
    </ul>
  )
}

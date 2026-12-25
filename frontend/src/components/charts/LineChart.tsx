/** Time-series chart: 2px lines, hairline grid, crosshair tooltip, keyboard readout. */
import { useState, type KeyboardEvent, type PointerEvent } from 'react'
import { useSize } from '../../hooks/useSize'
import { number } from '../../lib/format'
import { extent, linear, logTicks, niceTicks } from './scale'

export interface Series {
  name: string
  color: string
  values: ReadonlyArray<number | null | undefined>
}

export interface Band {
  color: string
  low: ReadonlyArray<number | null>
  high: ReadonlyArray<number | null>
}

interface Props {
  x: ReadonlyArray<number>
  series: Series[]
  label: string
  bands?: Band[]
  height?: number
  xLabel?: string
  yLabel?: string
  log?: boolean
  zero?: boolean
  format?: (v: number) => string
  thresholds?: Array<{ value: number; label: string }>
  compact?: boolean
}

export function LineChart({
  x,
  series,
  label,
  bands = [],
  height = 180,
  xLabel,
  yLabel,
  log = false,
  zero = false,
  format = (v) => number(v),
  thresholds = [],
  compact = false,
}: Props) {
  const [ref, { width }] = useSize<HTMLDivElement>()
  const [hover, setHover] = useState<number | null>(null)
  const margin = { left: compact ? 34 : 46, right: 10, top: 8, bottom: compact ? 16 : xLabel ? 32 : 20 }

  const usable = (v: number | null | undefined): v is number =>
    v !== null && v !== undefined && Number.isFinite(v) && (!log || v > 0)
  const all = [
    ...series.flatMap((s) => s.values),
    ...bands.flatMap((b) => [...b.low, ...b.high]),
    ...thresholds.map((t) => t.value),
  ].filter(usable)
  let [low, high] = extent(all) ?? [0, 1]
  if (zero && !log) low = Math.min(low, 0)
  if (low === high) {
    low = log ? low / 2 : low - 1
    high = log ? high * 2 : high + 1
  } else if (!log) {
    const pad = (high - low) * 0.08
    high += pad
    if (!zero || low < 0) low -= pad
  }
  const toY = (v: number) => (log ? Math.log10(v) : v)
  const xs = extent(x) ?? [0, 1]
  const sx = linear(xs, [margin.left, Math.max(width - margin.right, margin.left + 1)])
  const sy = linear([toY(low), toY(high)], [height - margin.bottom, margin.top])
  const yTicks = log ? logTicks(low, high) : niceTicks(low, high, compact ? 2 : 4)
  const xTicks = niceTicks(xs[0], xs[1], width < 320 ? 3 : 5)

  const path = (values: ReadonlyArray<number | null | undefined>) => {
    let d = ''
    let pen = false
    values.forEach((v, i) => {
      if (!usable(v)) {
        pen = false
        return
      }
      d += `${pen ? 'L' : 'M'}${sx(x[i]!).toFixed(1)},${sy(toY(v)).toFixed(1)}`
      pen = true
    })
    return d
  }

  const bandPath = (band: Band) => {
    const top = x.map((v, i) => (usable(band.high[i]) ? `${sx(v)},${sy(toY(band.high[i]!))}` : null))
    const bottom = x.map((v, i) => (usable(band.low[i]) ? `${sx(v)},${sy(toY(band.low[i]!))}` : null))
    const points = [...top.filter(Boolean), ...bottom.filter(Boolean).reverse()]
    return points.length > 2 ? `M${points.join('L')}Z` : ''
  }

  const nearest = (pixel: number) => {
    let best = 0
    for (let i = 1; i < x.length; i++) {
      if (Math.abs(sx(x[i]!) - pixel) < Math.abs(sx(x[best]!) - pixel)) best = i
    }
    return best
  }
  const onPointer = (e: PointerEvent<SVGSVGElement>) => {
    if (x.length) setHover(nearest(e.clientX - e.currentTarget.getBoundingClientRect().left))
  }
  const onKey = (e: KeyboardEvent<SVGSVGElement>) => {
    if (e.key !== 'ArrowLeft' && e.key !== 'ArrowRight') return
    e.preventDefault()
    e.stopPropagation()
    const move = e.key === 'ArrowRight' ? 1 : -1
    setHover((h) => Math.min(x.length - 1, Math.max(0, (h ?? x.length - 1) + move)))
  }
  const at = hover !== null && hover < x.length ? hover : null

  return (
    <div ref={ref} className="relative w-full">
      {series.length > 1 && (
        <div className="mb-1 flex flex-wrap gap-x-3 gap-y-0.5 text-[11.5px] text-ink-2">
          {series.map((s) => (
            <span key={s.name} className="inline-flex items-center gap-1.5">
              <span className="h-0.5 w-3 rounded" style={{ background: s.color }} />
              {s.name}
            </span>
          ))}
        </div>
      )}
      {width > 0 && (
        <svg
          width={width}
          height={height}
          role="img"
          aria-label={label}
          tabIndex={0}
          onPointerMove={onPointer}
          onPointerLeave={() => setHover(null)}
          onKeyDown={onKey}
          onBlur={() => setHover(null)}
          className="block touch-none overflow-visible"
        >
          {yTicks.map((t) => (
            <g key={t}>
              <line x1={margin.left} x2={width - margin.right} y1={sy(toY(t))} y2={sy(toY(t))} stroke="var(--color-line)" />
              <text x={margin.left - 6} y={sy(toY(t)) + 3} textAnchor="end" className="fill-ink-3 text-[10px] num">
                {log && t >= 10_000 ? `1e${Math.round(Math.log10(t))}` : format(t)}
              </text>
            </g>
          ))}
          {!compact &&
            xTicks.map((t) => (
              <text key={t} x={sx(t)} y={height - margin.bottom + 13} textAnchor="middle" className="fill-ink-3 text-[10px] num">
                {number(t, 4)}
              </text>
            ))}
          {xLabel && !compact && (
            <text x={(margin.left + width) / 2} y={height - 2} textAnchor="middle" className="fill-ink-3 text-[10.5px]">
              {xLabel}
            </text>
          )}
          {yLabel && (
            <text transform={`translate(10 ${(height - margin.bottom) / 2}) rotate(-90)`} textAnchor="middle" className="fill-ink-3 text-[10.5px]">
              {yLabel}
            </text>
          )}
          {bands.map((band, i) => (
            <path key={i} d={bandPath(band)} fill={band.color} opacity={0.12} />
          ))}
          {thresholds.map((t) => (
            <g key={t.label}>
              <line x1={margin.left} x2={width - margin.right} y1={sy(toY(t.value))} y2={sy(toY(t.value))} stroke="var(--color-ink-2)" strokeWidth={1.5} strokeDasharray="6 4" />
              <text x={width - margin.right} y={sy(toY(t.value)) - 4} textAnchor="end" className="fill-ink-2 text-[10px]">
                {t.label}
              </text>
            </g>
          ))}
          {series.map((s) => (
            <path key={s.name} d={path(s.values)} fill="none" style={{ stroke: s.color }} strokeWidth={2} strokeLinejoin="round" strokeLinecap="round" />
          ))}
          {at !== null && (
            <g>
              <line x1={sx(x[at]!)} x2={sx(x[at]!)} y1={margin.top} y2={height - margin.bottom} stroke="var(--color-line-strong)" />
              {series.map((s) => {
                const v = s.values[at]
                return usable(v) ? (
                  <circle key={s.name} cx={sx(x[at]!)} cy={sy(toY(v))} r={4} style={{ fill: s.color }} stroke="var(--color-surface)" strokeWidth={2} />
                ) : null
              })}
            </g>
          )}
        </svg>
      )}
      {at !== null && (
        <div
          className="glass pointer-events-none absolute top-1 z-30 rounded-md px-2 py-1 text-[11.5px] whitespace-nowrap"
          style={sx(x[at]!) > width / 2 ? { right: width - sx(x[at]!) + 8 } : { left: sx(x[at]!) + 8 }}
        >
          <div className="text-ink-3">
            {xLabel ?? 'x'} {number(x[at]!, 5)}
          </div>
          {series.map((s) => (
            <div key={s.name} className="flex items-center gap-1.5">
              <span className="h-0.5 w-2.5 rounded" style={{ background: s.color }} />
              <span className="font-semibold text-ink num">{usable(s.values[at]) ? format(s.values[at]!) : 'n/a'}</span>
              <span className="text-ink-2">{s.name}</span>
            </div>
          ))}
        </div>
      )}
      <span className="sr-only" aria-live="polite">
        {at !== null ? `${xLabel ?? 'x'} ${x[at]}: ${series.map((s) => `${s.name} ${s.values[at] ?? 'n/a'}`).join(', ')}` : ''}
      </span>
    </div>
  )
}

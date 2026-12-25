/** Points with optional identity line; hover shows the nearest point. */
import { useState, type PointerEvent } from 'react'
import { useSize } from '../../hooks/useSize'
import { number } from '../../lib/format'
import { extent, linear, niceTicks } from './scale'

export interface Points {
  name: string
  color: string
  x: ReadonlyArray<number>
  y: ReadonlyArray<number>
}

interface Props {
  groups: Points[]
  label: string
  xLabel: string
  yLabel: string
  diagonal?: boolean
  height?: number
}

export function ScatterChart({ groups, label, xLabel, yLabel, diagonal = false, height = 240 }: Props) {
  const [ref, { width }] = useSize<HTMLDivElement>()
  const [hover, setHover] = useState<{ group: number; index: number } | null>(null)
  const margin = { left: 52, right: 10, top: 8, bottom: 34 }

  const all = groups.flatMap((g) => (diagonal ? [...g.x, ...g.y] : []))
  const xd = extent(diagonal ? all : groups.flatMap((g) => g.x)) ?? [0, 1]
  const yd = diagonal ? xd : (extent(groups.flatMap((g) => g.y)) ?? [0, 1])
  const pad = (d: [number, number]): [number, number] => {
    const p = (d[1] - d[0]) * 0.05 || 1
    return [d[0] - p, d[1] + p]
  }
  const sx = linear(pad(xd), [margin.left, Math.max(width - margin.right, margin.left + 1)])
  const sy = linear(pad(yd), [height - margin.bottom, margin.top])

  const onPointer = (event: PointerEvent<SVGSVGElement>) => {
    const box = event.currentTarget.getBoundingClientRect()
    const px = event.clientX - box.left
    const py = event.clientY - box.top
    let best: { group: number; index: number } | null = null
    let distance = 18 * 18
    groups.forEach((g, group) => {
      g.x.forEach((x, index) => {
        const d = (sx(x) - px) ** 2 + (sy(g.y[index]!) - py) ** 2
        if (d < distance) {
          best = { group, index }
          distance = d
        }
      })
    })
    setHover(best)
  }
  const at = hover && groups[hover.group] && hover.index < groups[hover.group]!.x.length ? hover : null

  return (
    <div ref={ref} className="relative w-full">
      {groups.length > 1 && (
        <div className="mb-1 flex flex-wrap gap-x-3 text-[11.5px] text-ink-2">
          {groups.map((g) => (
            <span key={g.name} className="inline-flex items-center gap-1.5">
              <span className="size-2 rounded-full" style={{ background: g.color }} />
              {g.name}
            </span>
          ))}
        </div>
      )}
      {width > 0 && (
        <svg width={width} height={height} role="img" aria-label={label} onPointerMove={onPointer} onPointerLeave={() => setHover(null)} className="block">
          {niceTicks(...pad(yd), 4).map((t) => (
            <g key={t}>
              <line x1={margin.left} x2={width - margin.right} y1={sy(t)} y2={sy(t)} stroke="var(--color-line)" />
              <text x={margin.left - 6} y={sy(t) + 3} textAnchor="end" className="fill-ink-3 text-[10px] num">
                {number(t)}
              </text>
            </g>
          ))}
          {niceTicks(...pad(xd), width < 340 ? 3 : 5).map((t) => (
            <text key={t} x={sx(t)} y={height - margin.bottom + 13} textAnchor="middle" className="fill-ink-3 text-[10px] num">
              {number(t)}
            </text>
          ))}
          <text x={(margin.left + width) / 2} y={height - 3} textAnchor="middle" className="fill-ink-3 text-[10.5px]">
            {xLabel}
          </text>
          <text transform={`translate(11 ${(height - margin.bottom) / 2}) rotate(-90)`} textAnchor="middle" className="fill-ink-3 text-[10.5px]">
            {yLabel}
          </text>
          {diagonal && (
            <line x1={sx(xd[0])} y1={sy(xd[0])} x2={sx(xd[1])} y2={sy(xd[1])} stroke="var(--color-ink-2)" strokeWidth={1.25} strokeDasharray="5 4" />
          )}
          {groups.map((g) => (
            <g key={g.name} style={{ fill: g.color }}>
              {g.x.map((x, i) => (
                <circle key={i} cx={sx(x)} cy={sy(g.y[i]!)} r={2.6} opacity={0.7} />
              ))}
            </g>
          ))}
          {at && (
            <circle
              cx={sx(groups[at.group]!.x[at.index]!)}
              cy={sy(groups[at.group]!.y[at.index]!)}
              r={5}
              style={{ fill: groups[at.group]!.color }}
              stroke="var(--color-surface)"
              strokeWidth={2}
            />
          )}
        </svg>
      )}
      {at && (
        <div className="glass pointer-events-none absolute top-1 right-1 z-30 rounded-md px-2 py-1 text-[11.5px]">
          <div className="text-ink-2">{groups[at.group]!.name}</div>
          <div className="num">
            {xLabel}: {number(groups[at.group]!.x[at.index]!, 4)}
          </div>
          <div className="num">
            {yLabel}: {number(groups[at.group]!.y[at.index]!, 4)}
          </div>
        </div>
      )}
    </div>
  )
}

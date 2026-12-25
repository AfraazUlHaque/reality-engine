/** How a quantity is spread across the living organisms. */
import { useState } from 'react'
import { number } from '../../lib/format'
import { extent } from './scale'

interface Bin {
  from: number
  to: number
  count: number
}

/** Equal-width bins over `range`, or over the data; whole numbers get one bin per value when they fit. */
function histogram(values: number[], range?: [number, number], bins = 14): Bin[] {
  const found = extent(values)
  if (!found) return []
  const [low, top] = range ?? found
  const whole = !range && values.every(Number.isInteger) && top - low < bins
  const high = Math.max(whole ? top + 1 : top, low + (top > low ? 0 : 1))
  const count = whole ? high - low : bins
  const width = (high - low) / count
  const out = Array.from({ length: count }, (_, i) => ({ from: low + i * width, to: low + (i + 1) * width, count: 0 }))
  for (const v of values) out[Math.min(count - 1, Math.max(0, Math.floor((v - low) / width)))]!.count++
  return out
}

export function Histogram({ values, range, label, height = 96 }: { values: number[]; range?: [number, number]; label: string; height?: number }) {
  const [hover, setHover] = useState<number | null>(null)
  const bins = histogram(values, range)
  if (!bins.length) return <p className="text-[12px] text-ink-3">No living organisms to measure.</p>
  const tallest = Math.max(...bins.map((b) => b.count), 1)
  const whole = bins[0]!.to - bins[0]!.from === 1 && values.every(Number.isInteger)
  const shown = hover === null ? null : bins[hover]!
  const describe = (b: Bin) => (whole ? number(b.from) : `${number(b.from)} to ${number(b.to)}`)
  return (
    <div>
      <div
        className="flex items-end gap-0.5 border-b border-line-strong"
        style={{ height }}
        role="img"
        aria-label={`${label}: ${bins.map((b) => `${b.count} at ${describe(b)}`).join(', ')}`}
        onPointerLeave={() => setHover(null)}
      >
        {bins.map((b, i) => (
          <div key={i} className="flex h-full flex-1 items-end" onPointerEnter={() => setHover(i)}>
            <div
              className="w-full rounded-t-[4px] bg-(--series-1)"
              style={{ height: `${(b.count / tallest) * 100}%`, opacity: hover === null || hover === i ? 1 : 0.55 }}
            />
          </div>
        ))}
      </div>
      <div className="mt-0.5 flex justify-between text-[10px] text-ink-3 num">
        <span>{number(bins[0]!.from)}</span>
        <span className="text-ink-2">{shown ? `${shown.count} at ${describe(shown)}` : ''}</span>
        <span>{number(whole ? bins.at(-1)!.from : bins.at(-1)!.to)}</span>
      </div>
    </div>
  )
}

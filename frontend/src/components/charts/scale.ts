/** Axis helpers shared by the SVG charts. */

export function niceTicks(min: number, max: number, count: number): number[] {
  if (!(max > min)) return [min]
  const raw = (max - min) / Math.max(count, 1)
  const power = 10 ** Math.floor(Math.log10(raw))
  const step = ([1, 2, 2.5, 5, 10].find((m) => m * power >= raw) ?? 10) * power
  const ticks: number[] = []
  for (let v = Math.ceil(min / step) * step; v <= max + step * 1e-6; v += step) {
    ticks.push(Number(v.toPrecision(12)))
  }
  return ticks
}

/** Powers of ten inside [min, max], thinned to at most `count`; used for logarithmic axes. */
export function logTicks(min: number, max: number, count = 5): number[] {
  const first = Math.ceil(Math.log10(min))
  const last = Math.floor(Math.log10(max))
  const step = Math.max(1, Math.ceil((last - first + 1) / count))
  const ticks: number[] = []
  for (let e = first; e <= last; e += step) ticks.push(10 ** e)
  return ticks.length ? ticks : [min, max]
}

export const linear = (domain: [number, number], range: [number, number]) => {
  const span = domain[1] - domain[0] || 1
  return (v: number) => range[0] + ((v - domain[0]) / span) * (range[1] - range[0])
}

export function extent(values: Iterable<number | null | undefined>): [number, number] | null {
  let low = Infinity
  let high = -Infinity
  for (const v of values) {
    if (v === null || v === undefined || !Number.isFinite(v)) continue
    if (v < low) low = v
    if (v > high) high = v
  }
  return low <= high ? [low, high] : null
}

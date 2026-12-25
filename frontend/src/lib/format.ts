export const integer = (value: number) => Math.round(value).toLocaleString('en-US')

export function number(value: number | null | undefined, digits = 3): string {
  if (value === null || value === undefined || !Number.isFinite(value)) return 'n/a'
  if (value === 0) return '0'
  const magnitude = Math.abs(value)
  if (magnitude >= 1000) return integer(value)
  if (magnitude < 0.001) return value.toExponential(1)
  return String(Number(value.toPrecision(digits)))
}

export const percent = (value: number, digits = 0) => `${(value * 100).toFixed(digits)}%`

export const title = (text: string) =>
  text.replaceAll('_', ' ').replace(/^\w/, (c) => c.toUpperCase())

const METHOD_NAMES: Record<string, string> = {
  sindy: 'SINDy',
  symbolic: 'Symbolic regression',
  neural: 'Neural ensemble',
  hybrid: 'Neural-symbolic hybrid',
}
export const methodName = (key: string) => METHOD_NAMES[key] ?? key

/** One colour per selection strategy, the same on every chart. */
export const STRATEGY_COLOURS: Record<string, string> = {
  active: 'var(--series-1)',
  random: 'var(--series-2)',
  passive: 'var(--series-3)',
}

export const speciesColour =(hue: number, lightness = 66) => `hsl(${hue} 72% ${lightness}%)`

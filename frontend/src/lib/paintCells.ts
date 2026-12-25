/** Drawing one body patch: as a specimen when showing colour, as a grid of values otherwise. */
import type { CellRule } from './nca'
import { paintSpecimen } from './specimen'

export type CellView = 'colour' | 'alive' | number

const NEUTRAL = [42, 44, 47] as const
const NEGATIVE = [59, 130, 246] as const
const POSITIVE = [245, 158, 11] as const

const clamp01 = (v: number) => (v < 0 ? 0 : v > 1 ? 1 : v)

/** Colour of one cell for a single channel; `view` is the channel number, or the living share. */
function pixel(state: ArrayLike<number>, at: number, view: 'alive' | number): [number, number, number] {
  const value = view === 'alive' ? clamp01(state[at + 3]!) : Math.max(-1, Math.min(1, state[at + view]!))
  const pole = value < 0 ? NEGATIVE : POSITIVE
  const share = Math.abs(value)
  return [0, 1, 2].map((c) => NEUTRAL[c]! * (1 - share) + pole[c]! * share) as [number, number, number]
}

export function paintState(canvas: HTMLCanvasElement, rule: CellRule, state: Float32Array, view: CellView) {
  const cells = rule.patch * rule.patch
  if (view === 'colour') {
    const rgba = new Float32Array(cells * 4)
    for (let i = 0; i < cells; i++) {
      const at = i * rule.channels
      const alpha = clamp01(state[at + 3]!)
      for (let c = 0; c < 3; c++) rgba[i * 4 + c] = 255 * Math.min(alpha, clamp01(state[at + c]!))
      rgba[i * 4 + 3] = 255 * alpha
    }
    paintSpecimen(canvas, rgba, rule.patch, Math.floor(canvas.width / rule.patch))
    return
  }
  const context = canvas.getContext('2d')
  if (!context) return
  const size = canvas.width / rule.patch
  for (let i = 0; i < cells; i++) {
    const [r, g, b] = pixel(state, i * rule.channels, view)
    context.fillStyle = `rgb(${r | 0},${g | 0},${b | 0})`
    context.fillRect(Math.floor((i % rule.patch) * size), Math.floor(Math.floor(i / rule.patch) * size), Math.ceil(size), Math.ceil(size))
  }
}

/** A target body plan, given as premultiplied RGBA bytes. */
export function paintTarget(canvas: HTMLCanvasElement, patch: number, target: Uint8Array) {
  paintSpecimen(canvas, target, patch, Math.floor(canvas.width / patch))
}

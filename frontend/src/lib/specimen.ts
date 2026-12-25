/**
 * Draws one body the way it might look under a microscope: the grid of cells is smoothed into a
 * continuous outline with a brighter membrane, muted colour and a faint granule for every cell.
 * It is only a way of looking: the shape and the colours are still those of the cells.
 */

const smooth = (low: number, high: number, v: number) => {
  const t = Math.min(1, Math.max(0, (v - low) / (high - low)))
  return t * t * (3 - 2 * t)
}

/** Quadratic B-spline weights and the offset from the cell centre, for each output pixel within a cell. */
function phases(scale: number) {
  return Array.from({ length: scale }, (_, k) => {
    const t = (k + 0.5) / scale - 0.5
    return { t, w0: 0.5 * (0.5 - t) ** 2, w1: 0.75 - t * t, w2: 0.5 * (0.5 + t) ** 2 }
  })
}

const PHASES = new Map<number, ReturnType<typeof phases>>()
let scratch = new Float32Array(0)

/** A fixed pseudo-random number per cell, so the granules do not flicker. */
const grain = (column: number, row: number) => (((column * 73 + row * 151 + column * row * 37) % 17) / 16) * 0.3 - 0.1

export interface Target {
  data: Uint8ClampedArray
  /** Width of the whole image in pixels. */
  width: number
  x: number
  y: number
}

/**
 * `source` holds `patch × patch` premultiplied RGBA cells (0–255) starting at `offset`.  The body is
 * written, `scale` pixels to a cell, into `target`, which must be transparent there.
 */
export function renderSpecimen(source: ArrayLike<number>, offset: number, patch: number, scale: number, target: Target) {
  let weights = PHASES.get(scale)
  if (!weights) PHASES.set(scale, (weights = phases(scale)))
  const side = patch * scale
  if (scratch.length < side * patch * 4) scratch = new Float32Array(side * patch * 4)

  // Most of a patch is empty; only the box around its living cells needs work.
  let top = patch
  let bottom = -1
  let left = patch
  let right = -1
  for (let row = 0; row < patch; row++) {
    for (let column = 0; column < patch; column++) {
      if (source[offset + (row * patch + column) * 4 + 3]! > 8) {
        if (row < top) top = row
        bottom = row
        if (column < left) left = column
        if (column > right) right = column
      }
    }
  }
  if (bottom < 0) return
  top = Math.max(0, top - 1)
  left = Math.max(0, left - 1)
  bottom = Math.min(patch - 1, bottom + 1)
  right = Math.min(patch - 1, right + 1)
  const from = left * scale
  const to = (right + 1) * scale

  // Smooth along the rows, then down the columns.
  for (let row = top; row <= bottom; row++) {
    for (let x = from; x < to; x++) {
      const column = (x / scale) | 0
      const { w0, w1, w2 } = weights[x % scale]!
      const here = offset + (row * patch + column) * 4
      const before = column > 0 ? here - 4 : here
      const after = column < patch - 1 ? here + 4 : here
      const a = column > 0 ? w0 : 0
      const c = column < patch - 1 ? w2 : 0
      const out = (row * side + x) * 4
      scratch[out] = a * source[before]! + w1 * source[here]! + c * source[after]!
      scratch[out + 1] = a * source[before + 1]! + w1 * source[here + 1]! + c * source[after + 1]!
      scratch[out + 2] = a * source[before + 2]! + w1 * source[here + 2]! + c * source[after + 2]!
      scratch[out + 3] = a * source[before + 3]! + w1 * source[here + 3]! + c * source[after + 3]!
    }
  }

  const stride = side * 4
  const data = target.data
  for (let y = top * scale; y < (bottom + 1) * scale; y++) {
    const row = (y / scale) | 0
    const { t: dy, w0, w1, w2 } = weights[y % scale]!
    // Rows outside the box are empty, so they add nothing.
    const a = row > top ? w0 : 0
    const c = row < bottom ? w2 : 0
    const up = row > top ? stride : 0
    const down = row < bottom ? stride : 0
    for (let x = from; x < to; x++) {
      const here = row * stride + x * 4
      const density = (a * scratch[here - up + 3]! + w1 * scratch[here + 3]! + c * scratch[here + down + 3]!) / 255
      if (density < 0.14) continue

      const r = (a * scratch[here - up]! + w1 * scratch[here]! + c * scratch[here + down]!) / density
      const g = (a * scratch[here - up + 1]! + w1 * scratch[here + 1]! + c * scratch[here + down + 1]!) / density
      const b = (a * scratch[here - up + 2]! + w1 * scratch[here + 2]! + c * scratch[here + down + 2]!) / density

      const rise = smooth(0.14, 0.3, density)
      const membrane = rise * (1 - smooth(0.3, 0.62, density))
      const dx = weights[x % scale]!.t
      const granule = Math.max(0, 1 - (dx * dx + dy * dy) / 0.17)
      const shade = 0.8 + granule * grain((x / scale) | 0, row) + membrane * 0.34

      const grey = 0.3 * r + 0.59 * g + 0.11 * b
      const at = ((target.y + y) * target.width + target.x + x) * 4
      data[at] = (r + (grey - r) * 0.28) * shade + membrane * 34
      data[at + 1] = (g + (grey - g) * 0.28) * shade + membrane * 36
      data[at + 2] = (b + (grey - b) * 0.28) * shade + membrane * 38
      data[at + 3] = smooth(0.14, 0.34, density) * (214 + membrane * 41)
    }
  }
}

/** Size `canvas` to one body and draw it. */
export function paintSpecimen(canvas: HTMLCanvasElement, source: ArrayLike<number>, patch: number, scale: number) {
  const side = patch * scale
  if (canvas.width !== side || canvas.height !== side) canvas.width = canvas.height = side
  const context = canvas.getContext('2d')
  if (!context) return
  const image = context.createImageData(side, side)
  renderSpecimen(source, 0, patch, scale, { data: image.data, width: side, x: 0, y: 0 })
  context.putImageData(image, 0, 0)
}

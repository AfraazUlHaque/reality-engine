/**
 * The cell-update rule, in the browser.  A port of
 * backend/app/environments/cellular_automata/rules.py for a single body patch;
 * nca.test.ts checks it against output produced by the Python version.
 */
export const ALIVE = 0.1
const STATE_LIMIT = 8

export interface CellRule {
  channels: number
  patch: number
  genes: number
  hidden: number
  /** (4 * channels + genes) x hidden, row-major */
  w1: Float32Array
  b1: Float32Array
  /** hidden x channels, row-major */
  w2: Float32Array
}

export interface CellSettings {
  fireRate: number
  gain: number
  rotationDeg: number
  noise: number
}

export interface CellRulePayload {
  channels: number
  patch: number
  genes: number
  hidden: number
  w1: string
  b1: string
  w2: string
  targets: string
}

export function decodeBytes(base64: string): Uint8Array {
  const text = atob(base64)
  const out = new Uint8Array(text.length)
  for (let i = 0; i < text.length; i++) out[i] = text.charCodeAt(i)
  return out
}

/** Little-endian float32, as the server sends it. */
export function decodeFloats(base64: string): Float32Array {
  const bytes = decodeBytes(base64)
  const view = new DataView(bytes.buffer)
  const out = new Float32Array(bytes.length / 4)
  for (let i = 0; i < out.length; i++) out[i] = view.getFloat32(i * 4, true)
  return out
}

export function decodeRule(payload: CellRulePayload): CellRule {
  const { channels, patch, genes, hidden } = payload
  return { channels, patch, genes, hidden, w1: decodeFloats(payload.w1), b1: decodeFloats(payload.b1), w2: decodeFloats(payload.w2) }
}

/** A small seeded generator, so that a reset dish replays the same way. */
export function mulberry32(seed: number) {
  let a = seed >>> 0
  return () => {
    a = (a + 0x6d2b79f5) >>> 0
    let t = a
    t = Math.imul(t ^ (t >>> 15), t | 1)
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61)
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296
  }
}

/** A single seed cell in the middle of an empty patch. */
export function seedState(rule: CellRule): Float32Array {
  const { patch, channels } = rule
  const state = new Float32Array(patch * patch * channels)
  const centre = (Math.floor(patch / 2) * patch + Math.floor(patch / 2)) * channels
  state.fill(1, centre + 3, centre + channels)
  return state
}

/** Cells with some cell of alpha above ALIVE in their 3x3 neighbourhood. */
function aliveMask(state: Float32Array, patch: number, channels: number, out: Uint8Array) {
  for (let y = 0; y < patch; y++) {
    for (let x = 0; x < patch; x++) {
      let found = 0
      for (let dy = -1; dy <= 1 && !found; dy++) {
        for (let dx = -1; dx <= 1; dx++) {
          const ny = y + dy
          const nx = x + dx
          if (ny >= 0 && ny < patch && nx >= 0 && nx < patch && state[(ny * patch + nx) * channels + 3]! > ALIVE) {
            found = 1
            break
          }
        }
      }
      out[y * patch + x] = found
    }
  }
  return out
}

/** Advance one patch by one tick, returning a new state. */
export function stepCells(
  rule: CellRule,
  state: Float32Array,
  genes: ArrayLike<number>,
  settings: CellSettings,
  random: () => number,
): Float32Array {
  const { patch, channels, hidden, w1, b1, w2 } = rule
  const cells = patch * patch
  const features = 4 * channels + rule.genes
  const before = aliveMask(state, patch, channels, new Uint8Array(cells))
  const next = Float32Array.from(state)
  const input = new Float64Array(features)
  const activation = new Float64Array(hidden)
  const angle = (settings.rotationDeg * Math.PI) / 180
  const cos = Math.cos(angle)
  const sin = Math.sin(angle)
  for (let g = 0; g < rule.genes; g++) input[4 * channels + g] = genes[g]!

  // Reading only `state` and writing only `next` keeps the update synchronous.
  const at = (x: number, y: number, c: number) =>
    x >= 0 && x < patch && y >= 0 && y < patch ? state[(y * patch + x) * channels + c]! : 0

  for (let y = 0; y < patch; y++) {
    for (let x = 0; x < patch; x++) {
      if (!before[y * patch + x]) continue
      for (let c = 0; c < channels; c++) {
        const nw = at(x - 1, y - 1, c)
        const no = at(x, y - 1, c)
        const ne = at(x + 1, y - 1, c)
        const we = at(x - 1, y, c)
        const cc = at(x, y, c)
        const ea = at(x + 1, y, c)
        const sw = at(x - 1, y + 1, c)
        const so = at(x, y + 1, c)
        const se = at(x + 1, y + 1, c)
        const gx = (2 * (ea - we) + ne - nw + se - sw) / 8
        const gy = (2 * (so - no) + sw - nw + se - ne) / 8
        input[c] = cc
        input[channels + c] = settings.rotationDeg ? cos * gx - sin * gy : gx
        input[2 * channels + c] = settings.rotationDeg ? sin * gx + cos * gy : gy
        input[3 * channels + c] = (2 * (no + so + we + ea) + nw + ne + sw + se - 12 * cc) / 16
      }

      for (let j = 0; j < hidden; j++) activation[j] = b1[j]!
      for (let i = 0; i < features; i++) {
        const value = input[i]!
        if (value === 0) continue
        const row = i * hidden
        for (let j = 0; j < hidden; j++) activation[j]! += value * w1[row + j]!
      }

      const fires = random() < settings.fireRate
      const base = (y * patch + x) * channels
      if (fires) {
        for (let j = 0; j < hidden; j++) {
          const value = activation[j]!
          if (value <= 0) continue
          const row = j * channels
          for (let c = 0; c < channels; c++) next[base + c]! += settings.gain * value * w2[row + c]!
        }
      }
      if (settings.noise > 0) {
        for (let c = 4; c < channels; c++) {
          // Box-Muller: one normal sample per hidden channel.
          const radius = Math.sqrt(-2 * Math.log(1 - random()))
          next[base + c]! += settings.noise * radius * Math.cos(2 * Math.PI * random())
        }
      }
    }
  }

  const after = aliveMask(next, patch, channels, new Uint8Array(cells))
  for (let i = 0; i < cells; i++) {
    const alive = before[i] && after[i]
    for (let c = 0; c < channels; c++) {
      const k = i * channels + c
      next[k] = alive ? Math.min(STATE_LIMIT, Math.max(-STATE_LIMIT, next[k]!)) : 0
    }
  }
  return next
}

/** Erase every cell within `radius` cells of (cx, cy), in cell coordinates. */
export function wound(rule: CellRule, state: Float32Array, cx: number, cy: number, radius: number): Float32Array {
  const next = Float32Array.from(state)
  for (let y = 0; y < rule.patch; y++) {
    for (let x = 0; x < rule.patch; x++) {
      if ((x + 0.5 - cx) ** 2 + (y + 0.5 - cy) ** 2 <= radius * radius) {
        next.fill(0, (y * rule.patch + x) * rule.channels, (y * rule.patch + x + 1) * rule.channels)
      }
    }
  }
  return next
}

/** Body mass as the simulator measures it: alpha, clipped to [0, 1], summed over cells. */
export function cellMass(rule: CellRule, state: Float32Array): number {
  let mass = 0
  for (let i = 3; i < state.length; i += rule.channels) mass += Math.min(1, Math.max(0, state[i]!))
  return mass
}

/** Mean squared difference between the visible channels (RGBA) and a target of bytes. */
export function shapeError(rule: CellRule, state: Float32Array, target: Uint8Array): number {
  let total = 0
  const cells = rule.patch * rule.patch
  for (let i = 0; i < cells; i++) {
    for (let c = 0; c < 4; c++) {
      const value = Math.min(1, Math.max(0, state[i * rule.channels + c]!))
      total += (value - target[i * 4 + c]! / 255) ** 2
    }
  }
  return total / (cells * 4)
}

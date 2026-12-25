/**
 * Draws a universe on a 2D canvas.  Every pixel comes from a server frame: the
 * ground is the resource and biomass fields, and each organism is its own patch
 * of cells.  Positions are interpolated between the last two frames.
 */
import { renderSpecimen } from '../../lib/specimen'
import type { Frame, LifeFrame, ReactionFrame } from '../../services/stream'
import type { EventKind, Organism } from '../../types/api'

export interface Camera {
  x: number
  y: number
  zoom: number
}

export interface Size {
  width: number
  height: number
}

export interface DrawOptions {
  selected: number | null
  hovered: number | null
  brush: { x: number; y: number; radius: number } | null
}

const PATCH = 20 // cells along a body
const DETAIL = 3 // atlas pixels per cell
const SPRITE = PATCH * DETAIL
const STRIDE = SPRITE + 2
const COLUMNS = 16

/** Top-left pixel of the n-th organism's patch in the body atlas. */
export const atlasOrigin = (n: number) => ({ x: (n % COLUMNS) * STRIDE + 1, y: Math.floor(n / COLUMNS) * STRIDE + 1 })
/** A body is `BODY_PATCH` cells across in the world and `ATLAS_PATCH` pixels across in the atlas. */
export const BODY_PATCH = PATCH
export const ATLAS_PATCH = SPRITE

export const viewScale = (view: Size, world: Size, zoom: number) =>
  Math.min(view.width / world.width, view.height / world.height) * zoom

export const toWorld = (px: number, py: number, view: Size, world: Size, camera: Camera) => {
  const scale = viewScale(view, world, camera.zoom)
  return { x: (px - view.width / 2) / scale + camera.x, y: (py - view.height / 2) / scale + camera.y }
}

export const radiusOf = (organism: Organism) => Math.max(Math.sqrt(Math.max(organism.mass, 0) / Math.PI), 1.1)

/** Shortest signed difference on a wrapping axis. */
const wrapDelta = (d: number, size: number) => (((d % size) + size * 1.5) % size) - size / 2

type Rgb = [number, number, number]

/** 256-entry colour ramp over stops given as [position 0..1, colour]. */
function ramp(stops: Array<[number, Rgb]>): Uint8ClampedArray {
  const table = new Uint8ClampedArray(256 * 3)
  for (let i = 0; i < 256; i++) {
    const t = i / 255
    let k = 1
    while (k < stops.length - 1 && t > stops[k]![0]) k++
    const [a, from] = stops[k - 1]!
    const [b, to] = stops[k]!
    const u = Math.min(1, Math.max(0, (t - a) / (b - a)))
    for (let c = 0; c < 3; c++) table[i * 3 + c] = from[c]! + (to[c]! - from[c]!) * u
  }
  return table
}

// Ground colour by resource level (a dim culture medium); the server maps byte 255 to a level of 1.5.
const GROUND = ramp([
  [0, [9, 10, 10]],
  [0.18, [14, 16, 15]],
  [0.42, [23, 27, 23]],
  [0.66, [36, 43, 33]],
  [1, [66, 76, 54]],
])

const REAGENT = ramp([
  [0, [10, 11, 12]],
  [0.2, [29, 37, 48]],
  [0.45, [68, 94, 112]],
  [0.7, [146, 174, 180]],
  [1, [232, 233, 226]],
])

const EFFECTS: Partial<Record<EventKind, { colour: string; radius: number; duration: number }>> = {
  birth: { colour: '230,230,227', radius: 3.2, duration: 700 },
  death: { colour: '148,163,184', radius: 2.8, duration: 900 },
  predation: { colour: '235,98,99', radius: 4.2, duration: 800 },
  regeneration: { colour: '62,196,109', radius: 5, duration: 1100 },
  speciation: { colour: '152,135,239', radius: 8, duration: 1700 },
  disturbance: { colour: '233,180,76', radius: 13, duration: 1500 },
}

interface Effect {
  x: number
  y: number
  born: number
  colour: string
  radius: number
  duration: number
}

export class WorldRenderer {
  private field = document.createElement('canvas')
  private atlas = document.createElement('canvas')
  private fieldPixels: ImageData | null = null
  private atlasPixels: ImageData | null = null
  private frame: Frame | null = null
  private previous = new Map<number, { x: number; y: number }>()
  private shown = new Map<number, { x: number; y: number }>()
  private rocks: number[] = []
  private effects: Effect[] = []
  private arrivedAt = 0
  private interval = 66
  private lastSeq: number | null = null

  get world(): Size {
    if (!this.frame) return { width: 96, height: 96 }
    if (this.frame.kind === 'reaction') {
      const size = this.frame.header.blobs[0]!.shape[0]!
      return { width: size, height: size }
    }
    return { width: this.frame.header.width, height: this.frame.header.height }
  }

  get organisms(): Organism[] {
    return this.frame?.kind === 'life' ? this.frame.header.organisms : []
  }

  get fieldCanvas() {
    return this.field
  }

  /** Every body patch of the latest frame, laid out as `atlasOrigin` says. */
  get atlasCanvas() {
    return this.atlas
  }

  get latest(): Frame | null {
    return this.frame
  }

  /** Indices of the rock cells in the latest frame. */
  get rockCells(): readonly number[] {
    return this.rocks
  }

  /** Where every organism is at this moment, between the last two frames. */
  positionsAt(now: number) {
    this.interpolate(now)
    return this.shown
  }

  accept(frame: Frame, now: number) {
    const rewound = this.frame !== null && frame.header.step < this.frame.header.step
    if (rewound) {
      this.previous.clear()
      this.shown.clear()
      this.effects = []
      this.lastSeq = null
    }
    if (this.arrivedAt) {
      const gap = Math.min(250, Math.max(16, now - this.arrivedAt))
      this.interval += (gap - this.interval) * 0.3
    }
    this.arrivedAt = now
    this.frame = frame
    if (frame.kind === 'reaction') {
      this.paintReaction(frame)
      return
    }
    this.previous = new Map(this.shown)
    this.paintGround(frame)
    this.paintBodies(frame)
    const newest = frame.header.events.at(-1)?.seq
    if (this.lastSeq !== null) {
      for (const event of frame.header.events) {
        const style = EFFECTS[event.kind]
        if (event.seq > this.lastSeq && style && event.x >= 0) {
          this.effects.push({ x: event.x, y: event.y, born: now, ...style })
        }
      }
      this.effects = this.effects.slice(-80)
    }
    this.lastSeq = newest ?? this.lastSeq ?? 0
  }

  // ------------------------------------------------------------------ painting

  private surface(width: number, height: number, canvas: HTMLCanvasElement, pixels: ImageData | null) {
    if (canvas.width !== width || canvas.height !== height || !pixels) {
      canvas.width = width
      canvas.height = height
      return canvas.getContext('2d')!.createImageData(width, height)
    }
    return pixels
  }

  private paintGround(frame: LifeFrame) {
    const { width, height, temperature_gradient: gradient } = frame.header
    const pixels = (this.fieldPixels = this.surface(width, height, this.field, this.fieldPixels))
    const data = pixels.data
    this.rocks = []
    for (let row = 0; row < height; row++) {
      // Latitudinal temperature: warm bands lean amber, cool bands lean blue.
      const warmth = Math.sin((2 * Math.PI * (row + 0.5)) / height) * gradient
      for (let column = 0; column < width; column++) {
        const i = row * width + column
        const level = frame.resource[i]!
        const life = frame.biomass[i]! / 255
        const at = i * 4
        data[at] = GROUND[level * 3]! + life * 22 + Math.max(0, warmth) * 20
        data[at + 1] = GROUND[level * 3 + 1]! + life * 16
        data[at + 2] = GROUND[level * 3 + 2]! + life * 18 + Math.max(0, -warmth) * 18
        data[at + 3] = 255
        if (frame.obstacles[i]) this.rocks.push(i)
      }
    }
    this.field.getContext('2d')!.putImageData(pixels, 0, 0)
  }

  private paintReaction(frame: ReactionFrame) {
    const { width, height } = this.world
    const pixels = (this.fieldPixels = this.surface(width, height, this.field, this.fieldPixels))
    const data = pixels.data
    for (let i = 0; i < width * height; i++) {
      const v = frame.field[i * 2 + 1]!
      data[i * 4] = REAGENT[v * 3]!
      data[i * 4 + 1] = REAGENT[v * 3 + 1]!
      data[i * 4 + 2] = REAGENT[v * 3 + 2]!
      data[i * 4 + 3] = 255
    }
    this.field.getContext('2d')!.putImageData(pixels, 0, 0)
  }

  /** All bodies into one atlas; the server sends premultiplied RGBA. */
  private paintBodies(frame: LifeFrame) {
    const count = frame.header.organisms.length
    const rows = Math.max(1, Math.ceil(count / COLUMNS))
    const pixels = (this.atlasPixels = this.surface(COLUMNS * STRIDE, rows * STRIDE, this.atlas, this.atlasPixels))
    pixels.data.fill(0)
    for (let n = 0; n < count; n++) {
      const { x, y } = atlasOrigin(n)
      renderSpecimen(frame.bodies, n * PATCH * PATCH * 4, PATCH, DETAIL, { data: pixels.data, width: pixels.width, x, y })
    }
    this.atlas.getContext('2d')!.putImageData(pixels, 0, 0)
  }

  // ------------------------------------------------------------------ drawing

  private interpolate(now: number) {
    if (this.frame?.kind !== 'life') return
    const { width, height, organisms } = this.frame.header
    const alpha = Math.min(1, Math.max(0, (now - this.arrivedAt) / this.interval))
    this.shown.clear()
    for (const o of organisms) {
      const before = this.previous.get(o.id)
      if (!before) {
        this.shown.set(o.id, { x: o.x, y: o.y })
        continue
      }
      const x = before.x + wrapDelta(o.x - before.x, width) * alpha
      const y = before.y + wrapDelta(o.y - before.y, height) * alpha
      this.shown.set(o.id, { x: (x + width) % width, y: (y + height) % height })
    }
  }

  draw(context: CanvasRenderingContext2D, view: Size, camera: Camera, now: number, options: DrawOptions) {
    context.clearRect(0, 0, view.width, view.height)
    if (!this.frame) return
    const world = this.world
    const scale = viewScale(view, world, camera.zoom)
    const left = view.width / 2 - camera.x * scale
    const top = view.height / 2 - camera.y * scale
    const sx = (x: number) => left + x * scale
    const sy = (y: number) => top + y * scale

    context.save()
    context.beginPath()
    context.rect(left, top, world.width * scale, world.height * scale)
    context.clip()
    context.imageSmoothingEnabled = true
    context.imageSmoothingQuality = 'high'
    context.drawImage(this.field, left, top, world.width * scale, world.height * scale)

    if (this.frame.kind === 'life') {
      // One path for all rock cells, so neighbours merge into solid, irregular stones.
      context.beginPath()
      for (const i of this.rocks) {
        const x = i % world.width
        const y = Math.floor(i / world.width)
        const radius = scale * (0.66 + (((x * 7 + y * 13) % 5) / 5) * 0.2) // fixed by its place
        context.moveTo(sx(x + 0.5) + radius, sy(y + 0.5))
        context.arc(sx(x + 0.5), sy(y + 0.5), radius, 0, 2 * Math.PI)
      }
      context.fillStyle = '#4c4a45'
      context.fill()
      this.interpolate(now)
      this.drawOrganisms(context, world, scale, sx, sy, now, options)
      this.drawEffects(context, scale, sx, sy, now)
    }

    if (options.brush) {
      context.beginPath()
      context.arc(sx(options.brush.x), sy(options.brush.y), options.brush.radius * scale, 0, 2 * Math.PI)
      context.strokeStyle = 'rgba(217,169,79,0.9)'
      context.setLineDash([5, 5])
      context.lineWidth = 1.5
      context.stroke()
      context.setLineDash([])
    }
    context.restore()

    context.strokeStyle = 'rgba(148,163,184,0.22)'
    context.lineWidth = 1
    context.strokeRect(left - 0.5, top - 0.5, world.width * scale + 1, world.height * scale + 1)
  }

  private drawOrganisms(
    context: CanvasRenderingContext2D,
    world: Size,
    scale: number,
    sx: (x: number) => number,
    sy: (y: number) => number,
    now: number,
    options: DrawOptions,
  ) {
    const organisms = this.organisms
    organisms.forEach((o, n) => {
      const at = this.shown.get(o.id)!
      const side = PATCH * o.cell
      const origin = atlasOrigin(n)
      const reach = side / 2
      // Bodies that straddle an edge reappear on the opposite side of the torus.
      const xs = [at.x, ...(at.x < reach ? [at.x + world.width] : at.x > world.width - reach ? [at.x - world.width] : [])]
      const ys = [at.y, ...(at.y < reach ? [at.y + world.height] : at.y > world.height - reach ? [at.y - world.height] : [])]
      for (const x of xs) {
        for (const y of ys) {
          context.drawImage(
            this.atlas,
            origin.x,
            origin.y,
            SPRITE,
            SPRITE,
            sx(x - (PATCH / 2) * o.cell),
            sy(y - (PATCH / 2) * o.cell),
            side * scale,
            side * scale,
          )
        }
      }

      const ring = (radius: number, colour: string, width: number, dash: number[] = [], offset = 0) => {
        context.beginPath()
        context.arc(sx(at.x), sy(at.y), radius, 0, 2 * Math.PI)
        context.strokeStyle = colour
        context.lineWidth = width
        context.setLineDash(dash)
        context.lineDashOffset = offset
        context.stroke()
        context.setLineDash([])
      }
      const radius = radiusOf(o) * scale + 4
      if (o.healing) ring(radius, 'rgba(233,180,76,0.85)', 1.25, [3, 4], -now / 60)
      if (o.id === options.hovered && o.id !== options.selected) ring(radius + 2, 'rgba(231,235,243,0.6)', 1)
      if (o.id === options.selected) {
        ring(radius + 3, '#e6e6e3', 1.25)
      }
    })
  }

  private drawEffects(
    context: CanvasRenderingContext2D,
    scale: number,
    sx: (x: number) => number,
    sy: (y: number) => number,
    now: number,
  ) {
    this.effects = this.effects.filter((e) => now - e.born < e.duration)
    for (const e of this.effects) {
      const t = (now - e.born) / e.duration
      context.beginPath()
      context.arc(sx(e.x), sy(e.y), e.radius * scale * (0.3 + 0.9 * t), 0, 2 * Math.PI)
      context.strokeStyle = `rgba(${e.colour},${(0.8 * (1 - t)).toFixed(3)})`
      context.lineWidth = 1.5
      context.stroke()
    }
  }

  // ------------------------------------------------------------------ picking

  /** The organism under a world point, using the positions currently on screen. */
  pick(x: number, y: number): number | null {
    const { width, height } = this.world
    let best: number | null = null
    let distance = Infinity
    for (const o of this.organisms) {
      const at = this.shown.get(o.id) ?? o
      const d = Math.hypot(wrapDelta(x - at.x, width), wrapDelta(y - at.y, height))
      if (d < Math.max(radiusOf(o) * 1.35, 2) && d < distance) {
        best = o.id
        distance = d
      }
    }
    return best
  }
}

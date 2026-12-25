/**
 * The three.js buffers of the angled view, kept outside React: ground shaped by the resource field,
 * a block per rock cell, and one textured quad and one glow per organism.  Everything is rewritten
 * from the frame the flat renderer already holds, so both views show the same data.
 */
import * as THREE from 'three'
import type { Frame } from '../../services/stream'
import { ATLAS_PATCH, atlasOrigin, BODY_PATCH, radiusOf, type WorldRenderer } from './renderer'

const RELIEF = 9 // height of a full resource cell, in world units
const LIFT = 2.5 // how far above the ground organisms float
const ROCK_HEIGHT = RELIEF * 0.85
const MAX_BODIES = 200 // the largest population cap the server accepts
const MAX_CELLS = 160 * 160 // the largest world the server accepts

export interface Placed {
  x: number
  y: number
  z: number
  radius: number
}

/** Ground height above a point of the universe. */
export function heightAt(frame: Frame, x: number, y: number): number {
  const width = frame.kind === 'life' ? frame.header.width : frame.header.blobs[0]!.shape[0]!
  const height = frame.kind === 'life' ? frame.header.height : width
  const column = Math.min(width - 1, Math.max(0, Math.floor(x)))
  const row = Math.min(height - 1, Math.max(0, Math.floor(y)))
  const cell = row * width + column
  if (frame.kind === 'reaction') return (frame.field[cell * 2 + 1]! / 255) * RELIEF
  // Nothing grows under rock; keep the ground there level and let the rock block stand on it.
  return (frame.obstacles[cell] ? 0.5 : frame.resource[cell]! / 255) * RELIEF
}

function canvasTexture(canvas: HTMLCanvasElement) {
  const texture = new THREE.CanvasTexture(canvas)
  texture.colorSpace = THREE.SRGBColorSpace
  texture.generateMipmaps = false
  texture.minFilter = THREE.LinearFilter
  return texture
}

/** A soft white disc; each point tints it with its organism's colour. */
function glowSprite() {
  const canvas = document.createElement('canvas')
  canvas.width = canvas.height = 64
  const context = canvas.getContext('2d')!
  const gradient = context.createRadialGradient(32, 32, 0, 32, 32, 32)
  gradient.addColorStop(0, 'rgba(255,255,255,0.2)')
  gradient.addColorStop(0.45, 'rgba(255,255,255,0.05)')
  gradient.addColorStop(1, 'rgba(255,255,255,0)')
  context.fillStyle = gradient
  context.fillRect(0, 0, 64, 64)
  return canvasTexture(canvas)
}

/** One quad per possible organism; positions and texture coordinates change every frame. */
function quads() {
  const geometry = new THREE.BufferGeometry()
  geometry.setAttribute('position', new THREE.BufferAttribute(new Float32Array(MAX_BODIES * 12), 3))
  geometry.setAttribute('uv', new THREE.BufferAttribute(new Float32Array(MAX_BODIES * 8), 2))
  const index: number[] = []
  for (let n = 0; n < MAX_BODIES; n++) {
    const a = n * 4
    index.push(a, a + 2, a + 1, a + 2, a + 3, a + 1)
  }
  geometry.setIndex(index)
  geometry.setDrawRange(0, 0)
  return geometry
}

function blocks() {
  const mesh = new THREE.InstancedMesh(new THREE.BoxGeometry(1, ROCK_HEIGHT, 1), new THREE.MeshLambertMaterial(), MAX_CELLS)
  mesh.setColorAt(0, new THREE.Color()) // so the shader is built with per-block colour
  mesh.count = 0
  mesh.frustumCulled = false
  return mesh
}

function points() {
  const geometry = new THREE.BufferGeometry()
  geometry.setAttribute('position', new THREE.BufferAttribute(new Float32Array(MAX_BODIES * 3), 3))
  geometry.setAttribute('color', new THREE.BufferAttribute(new Float32Array(MAX_BODIES * 3), 3))
  geometry.setDrawRange(0, 0)
  return geometry
}

export class Scene3D {
  readonly ground: THREE.CanvasTexture
  readonly atlas: THREE.CanvasTexture
  readonly glow = glowSprite()
  readonly bodies = quads()
  readonly glows = points()
  readonly rocks = blocks()
  private rockKey = ''
  private renderer: WorldRenderer
  private shapes = new WeakMap<THREE.Texture, string>()
  private colour = new THREE.Color()

  constructor(renderer: WorldRenderer) {
    this.renderer = renderer
    this.ground = canvasTexture(renderer.fieldCanvas)
    this.atlas = canvasTexture(renderer.atlasCanvas)
  }

  /** Upload a canvas again.  The GPU copy cannot change size in place, so drop it when it does. */
  private upload(texture: THREE.CanvasTexture) {
    const canvas = texture.image as HTMLCanvasElement
    const shape = `${canvas.width}x${canvas.height}`
    if (this.shapes.get(texture) !== shape) {
      this.shapes.set(texture, shape)
      texture.dispose()
    }
    texture.needsUpdate = true
  }

  /** Raise the ground to the newest frame and send that frame's pictures to the GPU. */
  shapeGround(terrain: THREE.PlaneGeometry, width: number, height: number) {
    const frame = this.renderer.latest
    if (!frame) return
    const position = terrain.attributes.position as THREE.BufferAttribute
    for (let v = 0; v < position.count; v++) {
      const x = position.getX(v) + width / 2
      const y = height / 2 - position.getY(v)
      position.setZ(v, heightAt(frame, x, y))
    }
    position.needsUpdate = true
    terrain.computeVertexNormals()
    terrain.computeBoundingSphere()
    this.upload(this.ground)
    this.upload(this.atlas)
    this.placeRocks(width, height)
  }

  private placeRocks(width: number, height: number) {
    const cells = this.renderer.rockCells
    const key = `${width}x${height}:${cells.join()}`
    if (key === this.rockKey) return
    this.rockKey = key
    const at = new THREE.Matrix4()
    cells.forEach((cell, i) => {
      const x = cell % width
      const y = Math.floor(cell / width)
      at.makeTranslation(x + 0.5 - width / 2, ROCK_HEIGHT / 2, y + 0.5 - height / 2)
      this.rocks.setMatrixAt(i, at)
      this.rocks.setColorAt(i, this.colour.set((x * 7 + y * 13) % 3 === 0 ? '#77746b' : '#62605a'))
    })
    this.rocks.count = cells.length
    this.rocks.instanceMatrix.needsUpdate = true
    this.rocks.instanceColor!.needsUpdate = true
    this.rocks.computeBoundingSphere()
  }

  /** Move every body to where it is at this moment.  Returns where the selected one is. */
  placeBodies(now: number, width: number, height: number, selected: number | null): Placed | null {
    const frame = this.renderer.latest
    if (!frame) return null
    const shown = this.renderer.positionsAt(now)
    const organisms = this.renderer.organisms.slice(0, MAX_BODIES)
    const sheet = this.renderer.atlasCanvas
    const corners = this.bodies.attributes.position as THREE.BufferAttribute
    const uvs = this.bodies.attributes.uv as THREE.BufferAttribute
    const centres = this.glows.attributes.position as THREE.BufferAttribute
    const colours = this.glows.attributes.color as THREE.BufferAttribute
    let chosen: Placed | null = null

    for (const [n, o] of organisms.entries()) {
      const at = shown.get(o.id) ?? o
      const level = heightAt(frame, at.x, at.y) + LIFT
      const half = (BODY_PATCH * o.cell) / 2
      const x = at.x - width / 2
      const z = at.y - height / 2
      corners.setXYZ(n * 4, x - half, level, z - half)
      corners.setXYZ(n * 4 + 1, x + half, level, z - half)
      corners.setXYZ(n * 4 + 2, x - half, level, z + half)
      corners.setXYZ(n * 4 + 3, x + half, level, z + half)

      const origin = atlasOrigin(n)
      const left = origin.x / sheet.width
      const right = (origin.x + ATLAS_PATCH) / sheet.width
      const top = 1 - origin.y / sheet.height
      const bottom = 1 - (origin.y + ATLAS_PATCH) / sheet.height
      uvs.setXY(n * 4, left, top)
      uvs.setXY(n * 4 + 1, right, top)
      uvs.setXY(n * 4 + 2, left, bottom)
      uvs.setXY(n * 4 + 3, right, bottom)

      centres.setXYZ(n, x, level - 0.4, z)
      this.colour.setHSL(o.hue / 360, 0.85, 0.55)
      colours.setXYZ(n, this.colour.r, this.colour.g, this.colour.b)
      if (o.id === selected) chosen = { x, y: level, z, radius: radiusOf(o) }
    }

    for (const attribute of [corners, uvs, centres, colours]) attribute.needsUpdate = true
    this.bodies.setDrawRange(0, organisms.length * 6)
    this.glows.setDrawRange(0, organisms.length)
    this.bodies.computeBoundingSphere()
    return chosen
  }

  dispose() {
    const blockParts = [this.rocks, this.rocks.geometry, this.rocks.material as THREE.Material]
    for (const owned of [this.ground, this.atlas, this.glow, this.bodies, this.glows, ...blockParts]) owned.dispose()
  }
}

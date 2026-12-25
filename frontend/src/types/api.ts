/** Shapes returned by the backend (see backend/app/api). */

export type Kind = 'life' | 'reaction'
export type BodyView = 'rgba' | 'hidden'

export interface ParamSchema {
  type?: string
  minimum?: number
  maximum?: number
  default?: unknown
}

export interface ArchetypeInfo {
  name: string
  description: string
  hue: number
}

export interface TraitInfo {
  name: string
  low: number
  high: number
  description: string
}

export interface Meta {
  version: string
  presets: Record<string, { label: string; description: string; params: Record<string, unknown> }>
  schema: Record<string, ParamSchema>
  structural: string[]
  archetypes: ArchetypeInfo[]
  traits: TraitInfo[]
  patterns: Record<string, { feed: number; kill: number }>
  interventions: Record<string, string>
}

export interface UniverseSummary {
  id: string
  kind: Kind
  name: string
  preset: string
  group: string | null
  playing: boolean
  speed: number
  measured_rate: number
  step: number
  seed?: number
  population?: number
}

export interface UniverseDetail extends UniverseSummary {
  params?: Record<string, unknown>
  actions: Array<{ tick: number; action: string }>
}

export interface Organism {
  id: number
  slot: number
  x: number
  y: number
  vx: number
  vy: number
  energy: number
  mass: number
  age: number
  generation: number
  species: number
  hue: number
  cell: number
  need: number
  offspring: number
  aggression: number
  healing: boolean
}

export type EventKind =
  | 'birth'
  | 'death'
  | 'predation'
  | 'regeneration'
  | 'speciation'
  | 'extinction'
  | 'milestone'
  | 'disturbance'

export interface SimEvent {
  seq: number
  step: number
  kind: EventKind
  message: string
  ids: number[]
  x: number
  y: number
  priority: number
}

export interface SpeciesInfo {
  id: number
  name: string
  archetype: string
  hue: number
  founded: number
  extinct_at: number | null
  peak: number
  count: number
}

export type Stats = Record<string, number>

interface BaseHeader {
  type: 'frame'
  sid: string
  version: number
  step: number
  playing: boolean
  speed: number
  rate: number
  blobs: Array<{ name: string; shape: number[] }>
}

export interface LifeHeader extends BaseHeader {
  kind: 'life'
  width: number
  height: number
  temperature: number
  temperature_gradient: number
  stats: Stats
  totals: Record<string, number>
  species: SpeciesInfo[]
  disturbances: Array<{ kind: string; remaining: number }>
  organisms: Organism[]
  events: SimEvent[]
  patch: number
}

export interface ReactionHeader extends BaseHeader {
  kind: 'reaction'
  summary: {
    step: number
    pattern: string
    feed: number
    kill: number
    mean_u: number
    mean_v: number
    coverage: number
  }
}

export type FrameHeader = LifeHeader | ReactionHeader

export interface Mutation {
  gene: string
  from: number
  to: number
}

export interface Ancestor {
  id: number
  generation: number
  born: number
  died: number | null
  species: number
  archetype: string
  mutations: Mutation[]
}

interface OrganismRecord {
  id: number
  species: SpeciesInfo
  parent: number | null
  generation: number
  born: number
  died: number | null
  cause: string | null
  mutations: Mutation[]
  children: number[]
  ancestors: Ancestor[]
  step: number
}

export interface LivingOrganism extends OrganismRecord {
  alive: true
  x: number
  y: number
  age: number
  lifespan_limit: number
  energy: number
  energy_capacity: number
  reproduction_need: number
  mass: number
  health: number
  healing: boolean
  speed: number
  intake: number
  genome: {
    morphology: Record<string, number>
    size: number
    chemosensitivity: number
    crowd_aversion: number
    aggression: number
    fertility: number
  }
  hue: number
  fitness: { offspring: number; food_per_mass: number; net_energy_rate: number }
  sensed: { resource: number; gradient: [number, number]; temperature: number; biomass: number }
  cells: { alive: number; hidden_mean: number[]; hidden_std: number[] }
  interactions: Array<{ step: number; text: string }>
  body: string
  body_hidden: string
}

export interface DeadOrganism extends OrganismRecord {
  alive: false
  body: null
  body_hidden: null
}

export type OrganismDetail = LivingOrganism | DeadOrganism

export interface Analytics {
  step: number
  history: Record<string, number[]>
  species: SpeciesInfo[]
  totals: Record<string, number>
  survival: { time: number[]; survival: number[]; deaths: number[] }
  lineage: Array<{
    id: number
    parent: number
    generation: number
    born: number
    died: number | null
    species: number
    archetype: string
    alive: boolean
  }>
  mutation_counts: Record<string, number>
  traits: Record<string, number[]>
  trait_ranges: Record<string, [number, number]>
  energy: number[]
  mass: number[]
  age: number[]
  generation: number[]
  offspring: number[]
}

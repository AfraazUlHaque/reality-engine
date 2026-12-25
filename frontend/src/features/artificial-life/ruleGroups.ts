/** How the universe's parameters are presented: grouping, names, steps and plain explanations. */
export interface Field {
  key: string
  label: string
  step: number
  help: string
  /** Narrower than the server allows, where the full range would make the slider useless. */
  max?: number
}

export const GROUPS: ReadonlyArray<{ title: string; note: string; fields: Field[] }> = [
  {
    title: 'Founding the world',
    note: 'Read only when a universe is created',
    fields: [
      { key: 'width', label: 'Width', step: 8, help: 'World width in units' },
      { key: 'height', label: 'Height', step: 8, help: 'World height in units' },
      { key: 'initial_population', label: 'Founding organisms', step: 1, help: 'How many adults the world starts with' },
      { key: 'resource_level', label: 'Starting resources', step: 0.05, help: 'Resource level at the first tick' },
      { key: 'resource_patches', label: 'Rich patches', step: 1, help: 'Number of resource hot spots' },
      { key: 'obstacle_density', label: 'Rock cover', step: 0.005, help: 'Share of the ground covered by rock' },
    ],
  },
  {
    title: 'Resources',
    note: 'How food spreads, regrows and is eaten',
    fields: [
      { key: 'regrowth', label: 'Regrowth rate', step: 0.001, max: 0.1, help: 'Logistic regrowth of the resource' },
      { key: 'capacity', label: 'Carrying capacity', step: 0.05, help: 'Resource level regrowth aims for' },
      { key: 'inflow', label: 'Inflow', step: 0.0002, max: 0.01, help: 'Constant supply to every point' },
      { key: 'diffusion', label: 'Diffusion', step: 0.005, help: 'How fast resources spread' },
      { key: 'consumption', label: 'Feeding rate', step: 0.002, help: 'Most a unit of biomass can eat per tick' },
      { key: 'half_saturation', label: 'Half-saturation', step: 0.05, help: 'Resource level at which feeding is half speed' },
    ],
  },
  {
    title: 'Metabolism',
    note: 'What living costs',
    fields: [
      { key: 'assimilation', label: 'Energy per food', step: 0.05, help: 'Energy gained per unit eaten' },
      { key: 'metabolic_rate', label: 'Upkeep per unit mass', step: 0.001, help: 'Energy each unit of body costs per tick' },
      { key: 'thermal_sensitivity', label: 'Heat sensitivity', step: 0.1, help: 'How steeply upkeep rises with temperature' },
      { key: 'movement_cost', label: 'Cost of moving', step: 0.05, help: 'Energy per squared speed' },
      { key: 'temperature', label: 'Temperature', step: 0.05, help: '1 is temperate' },
      { key: 'temperature_gradient', label: 'North–south gradient', step: 0.01, help: 'Temperature difference across the world' },
    ],
  },
  {
    title: 'Movement',
    note: 'How bodies are pushed around',
    fields: [
      { key: 'drag', label: 'Drag', step: 0.01, help: 'Share of velocity lost each tick' },
      { key: 'chemotaxis', label: 'Pull towards food', step: 0.1, help: 'Strength of movement up resource gradients' },
      { key: 'crowding', label: 'Push from crowds', step: 0.05, help: 'Strength of movement away from other bodies' },
      { key: 'movement_noise', label: 'Jitter', step: 0.005, help: 'Random movement' },
    ],
  },
  {
    title: 'Reproduction and evolution',
    note: 'Who has offspring, and how they differ',
    fields: [
      { key: 'reproduction_threshold', label: 'Energy to reproduce', step: 0.1, help: 'Stored energy needed, relative to body size' },
      { key: 'maturity_age', label: 'Age of maturity', step: 10, help: 'Youngest age that can reproduce' },
      { key: 'max_age', label: 'Lifespan', step: 50, max: 4000, help: 'Typical age of death; applies to organisms born from now on' },
      { key: 'mutation_rate', label: 'Mutation rate', step: 0.05, help: 'Chance that each gene group changes at a birth' },
      { key: 'mutation_scale', label: 'Mutation size', step: 0.01, help: 'How large a change is' },
      { key: 'population_cap', label: 'Population cap', step: 5, help: 'No births beyond this many' },
    ],
  },
  {
    title: 'Cellular rule',
    note: 'How cells interact inside every body',
    fields: [
      { key: 'cell_fire_rate', label: 'Share of cells updating', step: 0.05, help: 'Probability that a cell updates each step' },
      { key: 'cell_update_gain', label: 'Update strength', step: 0.05, help: 'Multiplies every proposed change' },
      { key: 'cell_noise', label: 'Noise inside cells', step: 0.005, help: 'Random disturbance of hidden channels' },
      { key: 'neighbourhood_rotation', label: 'Neighbourhood rotation', step: 5, help: 'Degrees by which each cell’s senses are turned' },
    ],
  },
]

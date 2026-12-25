/** Ready-made ways for one universe to differ from another. */
export const VARIANT_CHOICES: ReadonlyArray<{ label: string; hint: string; changes: Record<string, unknown> }> = [
  { label: 'Baseline', hint: 'No changes', changes: {} },
  { label: 'Rich resources', hint: 'Fast regrowth and a higher capacity', changes: { regrowth: 0.045, inflow: 0.003, capacity: 1.35 } },
  { label: 'Poor resources', hint: 'Slow regrowth and little inflow', changes: { regrowth: 0.008, inflow: 0.0008 } },
  { label: 'High mutation', hint: 'Mutations on most births, larger steps', changes: { mutation_rate: 0.85, mutation_scale: 0.3 } },
  { label: 'No mutation', hint: 'Offspring are exact copies', changes: { mutation_rate: 0 } },
  { label: 'Hot', hint: 'Upkeep costs more', changes: { temperature: 1.35 } },
  { label: 'Rotated cells', hint: 'The cellular neighbourhood is turned by 35 degrees', changes: { neighbourhood_rotation: 35 } },
  { label: 'Noisy cells', hint: 'Random disturbance inside every body', changes: { cell_noise: 0.05 } },
  { label: 'No predation', hint: 'Organisms cannot bite each other', changes: { predation: false } },
]

export const variantsFor = (labels: string[]) =>
  VARIANT_CHOICES.filter((v) => labels.includes(v.label)).map(({ label, changes }) => ({ label, changes }))

/** "regrowth 0.045, inflow 0.003" for display. */
export const describeChanges = (changes: Record<string, unknown>) =>
  Object.entries(changes)
    .map(([key, value]) => `${key.replaceAll('_', ' ')} ${String(value)}`)
    .join(', ') || 'unchanged'

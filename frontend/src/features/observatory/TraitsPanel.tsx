/** Heritable traits, mutation counts, fitness proxies and lifespans. */
import { BarList } from '../../components/charts/BarList'
import { ChartCard, DataTable } from '../../components/charts/ChartCard'
import { Histogram } from '../../components/charts/Histogram'
import { LineChart } from '../../components/charts/LineChart'
import { integer, number, title } from '../../lib/format'
import type { Analytics, Meta } from '../../types/api'

/** A Kaplan-Meier estimate holds its value until the next death, so it is drawn as steps. */
function steps(time: number[], survival: number[]) {
  const x: number[] = []
  const y: number[] = []
  time.forEach((t, i) => {
    if (i > 0) {
      x.push(t)
      y.push(survival[i - 1]!)
    }
    x.push(t)
    y.push(survival[i]!)
  })
  return { x, y }
}

/** Mean of each heritable trait among the living, generation by generation. */
function byGeneration(data: Analytics) {
  const groups = new Map<number, number[]>()
  data.generation.forEach((g, i) => groups.set(g, [...(groups.get(g) ?? []), i]))
  const mean = (values: number[], at: number[]) => at.reduce((sum, i) => sum + values[i]!, 0) / at.length
  return [...groups]
    .sort(([a], [b]) => a - b)
    .map(([generation, at]) => [
      generation,
      at.length,
      ...Object.values(data.traits).map((values) => mean(values, at)),
      mean(data.energy, at),
      mean(data.offspring, at),
    ])
}

const MEASURES = [
  ['offspring', 'Offspring so far', 'Reproductive success of the living'],
  ['energy', 'Stored energy', 'Reserves available for upkeep and reproduction'],
  ['mass', 'Body mass', 'Living cells weighted by their alpha channel'],
  ['age', 'Age', 'Ticks since birth'],
  ['generation', 'Generation', 'Steps from a founder'],
] as const

export function TraitsPanel({ data, meta }: { data: Analytics; meta: Meta | null }) {
  const km = steps(data.survival.time, data.survival.survival)
  const mutations = Object.entries(data.mutation_counts).map(([gene, count]) => ({
    label: gene.startsWith('morph:') ? `body plan: ${gene.slice(6)}` : title(gene).toLowerCase(),
    value: count,
  }))
  const described = new Map(meta?.traits.map((t) => [t.name, t.description]))

  const x = data.history.step ?? []

  return (
    <div className="space-y-3">
      <section className="panel p-4">
        <h3 className="text-[13px] font-medium">Generations compared</h3>
        <p className="mb-2 text-[11.5px] text-ink-3">
          Means over the organisms alive now. A difference between generations can come from selection or from chance.
        </p>
        <DataTable
          headers={['Generation', 'Living', ...Object.keys(data.traits).map(title), 'Stored energy', 'Offspring']}
          rows={byGeneration(data).map((row) => row.map((v, i) => (i < 2 ? v : number(v))))}
        />
      </section>

      <div className="grid gap-3 lg:grid-cols-2 2xl:grid-cols-3">
        {Object.keys(data.traits).map((trait) => (
          <ChartCard
            key={trait}
            title={`Mean ${title(trait).toLowerCase()} over time`}
            table={{ headers: ['Tick', 'Mean'], rows: x.map((t, i) => [t, data.history[trait]?.[i] ?? null]) }}
          >
            <LineChart
              compact
              height={90}
              label={`Mean ${trait} of the living over time`}
              x={x}
              series={[{ name: 'mean', color: 'var(--series-1)', values: data.history[trait] ?? [] }]}
            />
          </ChartCard>
        ))}
      </div>

      <h3 className="pt-1 text-[13px] font-medium">Spread among the living</h3>
      <div className="grid gap-3 lg:grid-cols-2 2xl:grid-cols-3">
        {Object.entries(data.traits).map(([trait, values]) => (
          <ChartCard key={trait} title={title(trait)} note={described.get(trait) ?? 'Heritable trait'}>
            <Histogram values={values} range={data.trait_ranges[trait]} label={title(trait)} />
          </ChartCard>
        ))}
        {MEASURES.map(([key, heading, note]) => (
          <ChartCard key={key} title={heading} note={note}>
            <Histogram values={data[key]} label={heading} />
          </ChartCard>
        ))}
      </div>
      <div className="grid gap-3 lg:grid-cols-2">
        <ChartCard
          title="Survival"
          note={`Kaplan-Meier estimate from ${integer(data.survival.deaths[0] ?? 0)} deaths; the living count as still surviving`}
          table={{ headers: ['Age (ticks)', 'Share surviving'], rows: data.survival.time.map((t, i) => [t, data.survival.survival[i]!]) }}
        >
          <LineChart
            zero
            label="Share of organisms surviving to each age"
            xLabel="age in ticks"
            x={km.x}
            series={[{ name: 'surviving', color: 'var(--series-1)', values: km.y }]}
          />
        </ChartCard>
        <ChartCard title="Mutations" note="Changes to each gene among all recorded births">
          {mutations.length ? (
            <BarList rows={mutations} format={integer} />
          ) : (
            <p className="text-[12px] text-ink-3">No mutations yet.</p>
          )}
        </ChartCard>
      </div>
    </div>
  )
}

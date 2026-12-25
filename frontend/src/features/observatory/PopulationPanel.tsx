/** How the population has changed since the universe began. */
import { ChartCard, DataTable } from '../../components/charts/ChartCard'
import { LineChart, type Series } from '../../components/charts/LineChart'
import { Stat } from '../../components/ui'
import { integer, percent, speciesColour, title } from '../../lib/format'
import type { Analytics } from '../../types/api'

const CHARTS: Array<{ title: string; note: string; keys: Array<[key: string, name: string]> }> = [
  { title: 'Population', note: 'Living organisms', keys: [['population', 'organisms']] },
  { title: 'Births and deaths', note: 'Totals since the start', keys: [['births', 'births'], ['deaths', 'deaths']] },
  { title: 'Species', note: 'Species with at least one living member', keys: [['species', 'species']] },
  { title: 'Species diversity', note: 'Shannon index over species abundances', keys: [['shannon', 'Shannon index']] },
  { title: 'Morphological diversity', note: 'Spread of body shapes, measured on their cells', keys: [['morph_diversity', 'diversity']] },
  { title: 'Behavioural diversity', note: 'Spread of movement speeds', keys: [['behaviour_diversity', 'speed spread']] },
  { title: 'Stored energy', note: 'Mean per organism', keys: [['mean_energy', 'energy']] },
  { title: 'Biomass', note: 'Total mass of living cells', keys: [['total_biomass', 'biomass']] },
  { title: 'Resources', note: 'Mean resource level across the world', keys: [['mean_resource', 'resource']] },
  { title: 'Energy efficiency', note: 'Energy gained from food ÷ energy spent on upkeep and movement; above 1 is a surplus', keys: [['energy_efficiency', 'gain ÷ cost']] },
  { title: 'Generations', note: 'Depth of the living lineages', keys: [['mean_generation', 'mean'], ['max_generation', 'deepest']] },
  { title: 'Regeneration', note: 'Wounded organisms that regrew 90% of their mass within 300 ticks, or did not', keys: [['regeneration_success', 'healed'], ['regeneration_failure', 'did not']] },
]

export function PopulationPanel({ data }: { data: Analytics }) {
  const { totals, history } = data
  const x = history.step ?? []
  const healed = totals.regeneration_success ?? 0
  const wounds = healed + (totals.regeneration_failure ?? 0)
  const facts: Array<[string, string]> = [
    ['Births', integer(totals.births ?? 0)],
    ['Deaths', integer(totals.deaths ?? 0)],
    ['Starved', integer(totals.starvation ?? 0)],
    ['Old age', integer(totals.old_age ?? 0)],
    ['Eaten', integer(totals.predation ?? 0)],
    ['Bites', integer(totals.bites ?? 0)],
    ['New species', integer(totals.speciations ?? 0)],
    ['Extinctions', integer(totals.extinctions ?? 0)],
    ['Mutations', integer(totals.mutations ?? 0)],
    ['Wounds healed', wounds ? percent(healed / wounds) : 'none yet'],
  ]
  const species = [...data.species].sort((a, b) => b.count - a.count || b.peak - a.peak)

  return (
    <div className="space-y-3">
      <div className="panel grid grid-cols-2 gap-3 p-4 sm:grid-cols-5">
        {facts.map(([label, value]) => (
          <Stat key={label} label={label} value={<span className="num">{value}</span>} />
        ))}
      </div>
      <div className="grid gap-3 lg:grid-cols-2 2xl:grid-cols-3">
        {CHARTS.map((chart) => {
          const series: Series[] = chart.keys.map(([key, name], i) => ({
            name,
            color: `var(--series-${i + 1})`,
            values: history[key] ?? [],
          }))
          return (
            <ChartCard
              key={chart.title}
              title={chart.title}
              note={chart.note}
              table={{
                headers: ['Tick', ...chart.keys.map(([, name]) => title(name))],
                rows: x.map((tick, i) => [tick, ...series.map((s) => s.values[i] ?? null)]),
              }}
            >
              <LineChart label={chart.title} xLabel="tick" x={x} series={series} zero height={150} />
            </ChartCard>
          )
        })}
      </div>
      <section className="panel p-4">
        <h3 className="mb-2 text-[13px] font-medium">Species</h3>
        <div className="max-h-[300px] overflow-auto">
          <DataTable
            headers={['Name', 'Body plan', 'Living', 'Most at once', 'Founded', 'Status']}
            rows={species.map((s) => [
              s.name,
              s.archetype,
              s.count,
              s.peak,
              `tick ${integer(s.founded)}`,
              s.extinct_at === null ? 'living' : `extinct at tick ${integer(s.extinct_at)}`,
            ])}
          />
        </div>
        <div className="mt-2 flex flex-wrap gap-x-3 gap-y-1 text-[11.5px] text-ink-2">
          {species
            .filter((s) => s.count > 0)
            .map((s) => (
              <span key={s.id} className="inline-flex items-center gap-1.5">
                <span className="size-2 rounded-full" style={{ background: speciesColour(s.hue) }} />
                {s.name}
              </span>
            ))}
        </div>
      </section>
    </div>
  )
}

import { ChartCard } from '../../components/charts/ChartCard'
import { LineChart } from '../../components/charts/LineChart'
import { Stat } from '../../components/ui'
import type { Vital } from '../../hooks/useUniverseStream'
import { integer, number, percent, speciesColour } from '../../lib/format'
import type { LifeHeader } from '../../types/api'

const CHARTS = [
  { key: 'population', label: 'Population', digits: 0 },
  { key: 'species', label: 'Living species', digits: 0 },
  { key: 'mean_energy', label: 'Mean energy per organism', digits: 2 },
  { key: 'mean_resource', label: 'Mean resource level', digits: 3 },
] as const

export function StatsPanel({ header, vitals }: { header: LifeHeader; vitals: Vital[] }) {
  const { stats, totals, species } = header
  const steps = vitals.map((v) => v.step)
  const healed = totals.regeneration_success ?? 0
  const tried = healed + (totals.regeneration_failure ?? 0)
  return (
    <div className="space-y-4 p-4">
      <div className="grid grid-cols-3 gap-x-3 gap-y-4">
        <Stat label="Births" value={integer(totals.births ?? 0)} />
        <Stat label="Deaths" value={integer(totals.deaths ?? 0)} />
        <Stat label="Max generation" value={integer(stats.max_generation ?? 0)} />
        <Stat label="Mutations" value={integer(totals.mutations ?? 0)} />
        <Stat label="Predation bites" value={integer(totals.bites ?? 0)} />
        <Stat
          label="Regrowth"
          value={tried ? percent(healed / tried) : 'n/a'}
          hint={`${healed} of ${tried} wounded organisms regained 90% of their mass`}
        />
      </div>

      {CHARTS.map((chart) => {
        const values = vitals.map((v) => v[chart.key])
        const now = values.at(-1)
        const format = (v: number) => (chart.digits === 0 ? integer(v) : number(v, chart.digits + 1))
        return (
          <ChartCard
            key={chart.key}
            title={chart.label}
            value={now === undefined ? 'n/a' : format(now)}
            table={{ headers: ['Tick', chart.label], rows: vitals.map((v) => [v.step, v[chart.key]]) }}
          >
            <LineChart
              compact
              height={72}
              zero={chart.digits === 0}
              label={`${chart.label} over time`}
              xLabel="tick"
              x={steps}
              series={[{ name: chart.label, color: 'var(--series-1)', values }]}
              format={format}
            />
          </ChartCard>
        )
      })}

      <section>
        <h3 className="eyebrow mb-2">Living species</h3>
        <ul>
          {species
            .slice()
            .sort((a, b) => b.count - a.count)
            .map((s) => (
              <li key={s.id} className="flex items-center gap-2 py-0.5 text-[12px]">
                <span className="size-2.5 shrink-0 rounded-full" style={{ background: speciesColour(s.hue) }} />
                <span className="min-w-0 flex-1 truncate text-ink">{s.name}</span>
                <span className="text-ink-3">{s.archetype}</span>
                <span className="w-8 text-right text-ink num">{s.count}</span>
              </li>
            ))}
        </ul>
      </section>
    </div>
  )
}

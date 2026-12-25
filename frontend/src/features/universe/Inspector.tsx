/** Everything the server knows about the selected organism, refreshed while you watch. */
import { useEffect, useRef, useState, type ReactNode } from 'react'
import { useUi } from '../../app/store'
import { Badge, Button, EmptyState, ErrorNote, Meter, Spinner, Tabs } from '../../components/ui'
import { BODY_SIZE, decodeBytes } from '../../lib/bodies'
import { integer, number, percent, speciesColour, title } from '../../lib/format'
import { paintSpecimen } from '../../lib/specimen'
import { api, errorMessage } from '../../services/api'
import type { LivingOrganism, Meta, OrganismDetail } from '../../types/api'

const REFRESH_MS = 800

interface Props {
  universeId: string
  meta: Meta | null
  onFocus: (x: number, y: number) => void
}

export function Inspector({ universeId, meta, onFocus }: Props) {
  const selected = useUi((s) => s.selectedId)
  const [detail, setDetail] = useState<OrganismDetail | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    if (selected === null) return
    const controller = new AbortController()
    let timer: number | undefined
    const load = async () => {
      try {
        const next = await api.organism(universeId, selected, controller.signal)
        if (controller.signal.aborted) return
        setDetail(next)
        setError(null)
      } catch (e) {
        if (controller.signal.aborted) return
        setError(errorMessage(e))
      }
      timer = window.setTimeout(load, REFRESH_MS)
    }
    void load()
    return () => {
      controller.abort()
      window.clearTimeout(timer)
    }
  }, [universeId, selected, attempt])

  if (selected === null) {
    return (
      <EmptyState title="No organism selected">
        Click any organism to see its cells, genome, energy, senses and family line.
      </EmptyState>
    )
  }
  if (!detail || detail.id !== selected) {
    return error ? (
      <div className="p-3">
        <ErrorNote message={error} onRetry={() => setAttempt((n) => n + 1)} />
      </div>
    ) : (
      <Spinner label={`Reading organism #${selected}`} />
    )
  }
  return <Record key={detail.id} detail={detail} meta={meta} universeId={universeId} onFocus={onFocus} />
}

function Section({ heading, children }: { heading: string; children: ReactNode }) {
  return (
    <section className="border-t border-line px-4 py-3.5">
      <h3 className="eyebrow mb-2">{heading}</h3>
      {children}
    </section>
  )
}

function Row({ label, value }: { label: string; value: ReactNode }) {
  return (
    <div className="flex justify-between gap-3 py-0.5 text-[12px]">
      <span className="text-ink-2">{label}</span>
      <span className="text-right text-ink num">{value}</span>
    </div>
  )
}

function Portrait({ body }: { body: string | null }) {
  const ref = useRef<HTMLCanvasElement>(null)
  useEffect(() => {
    if (ref.current && body) paintSpecimen(ref.current, decodeBytes(body), BODY_SIZE, 8)
  }, [body])
  return (
    <canvas
      ref={ref}
      role="img"
      aria-label="The cells of this organism"
      className="size-24 shrink-0 rounded-md border border-line bg-black"
    />
  )
}

/** Hidden channels are signed: blue below zero, orange above, grey at zero. */
function channelColour(value: number) {
  const pole = value < 0 ? [51, 140, 237] : [231, 102, 36]
  const base = [42, 49, 72]
  const t = Math.min(1, Math.abs(value))
  return `rgb(${base.map((b, i) => Math.round(b + (pole[i]! - b) * t)).join(' ')})`
}

function Record({
  detail,
  meta,
  universeId,
  onFocus,
}: {
  detail: OrganismDetail
  meta: Meta | null
  universeId: string
  onFocus: (x: number, y: number) => void
}) {
  const select = useUi((s) => s.select)
  const notify = useUi((s) => s.notify)
  const [view, setView] = useState<'body' | 'body_hidden'>('body')
  // A dead organism keeps the last picture that was taken of it while this panel was open.
  const [lastBody, setLastBody] = useState<{ body: string; body_hidden: string } | null>(null)
  if (detail.alive && lastBody?.body !== detail.body) {
    setLastBody({ body: detail.body, body_hidden: detail.body_hidden })
  }
  const picture = lastBody?.[view] ?? null

  const wound = async () => {
    try {
      await api.intervene(universeId, { kind: 'damage', organism_id: detail.id })
      notify(`Wounded #${detail.id}. Watch its cells regrow.`)
    } catch (e) {
      notify(errorMessage(e), 'error')
    }
  }

  const species = detail.species
  return (
    <div className="pb-2">
      <div className="flex gap-3 p-3">
        <Portrait body={picture} />
        <div className="min-w-0 flex-1">
          <div className="flex items-center gap-2">
            <span className="font-mono text-lg text-ink">#{detail.id}</span>
            <Badge tone={detail.alive ? 'good' : 'bad'}>{detail.alive ? 'Alive' : 'Dead'}</Badge>
          </div>
          <div className="flex items-center gap-1.5 text-[12.5px] text-ink">
            <span className="size-2.5 shrink-0 rounded-full" style={{ background: speciesColour(species.hue) }} />
            <span className="truncate">{species.name}</span>
          </div>
          <div className="text-[11.5px] text-ink-2">
            Generation {detail.generation} · born at tick {integer(detail.born)}
          </div>
          <div className="text-[11.5px] text-ink-2">
            {detail.parent ? (
              <button type="button" className="cursor-pointer text-accent hover:underline" onClick={() => select(detail.parent)}>
                Parent #{detail.parent}
              </button>
            ) : (
              'Founder'
            )}
            {' · '}
            {detail.children.length} {detail.children.length === 1 ? 'child' : 'children'}
          </div>
        </div>
      </div>

      <div className="flex flex-wrap items-center gap-2 px-3 pb-2">
        {detail.alive && (
          <>
            <Button icon="target" onClick={() => onFocus(detail.x, detail.y)}>
              Focus
            </Button>
            <Button icon="wound" onClick={wound}>
              Wound
            </Button>
          </>
        )}
        <Button variant="ghost" icon="eye" onClick={() => setView((v) => (v === 'body' ? 'body_hidden' : 'body'))}>
          {view === 'body' ? 'Show hidden state' : 'Show appearance'}
        </Button>
      </div>

      {detail.alive ? (
        <Living detail={detail} meta={meta} />
      ) : (
        <Section heading="Death">
          <Row label="Cause" value={detail.cause ? title(detail.cause) : 'n/a'} />
          <Row label="Died at tick" value={detail.died === null ? 'n/a' : integer(detail.died)} />
          <Row label="Lived for" value={detail.died === null ? 'n/a' : `${integer(detail.died - detail.born)} ticks`} />
        </Section>
      )}

      <Section heading="Mutations at birth">
        {detail.mutations.length ? (
          detail.mutations.map((m, i) => (
            <Row key={i} label={m.gene.replace('morph:', 'body plan: ').replaceAll('_', ' ')} value={`${number(m.from)} → ${number(m.to)}`} />
          ))
        ) : (
          <div className="text-[12px] text-ink-3">None: a faithful copy of its parent, or a founder.</div>
        )}
      </Section>

      <Section heading="Family line">
        {detail.ancestors.length ? (
          <ol className="space-y-0.5">
            {detail.ancestors.map((a) => (
              <li key={a.id}>
                <button
                  type="button"
                  onClick={() => select(a.id)}
                  className="flex w-full cursor-pointer justify-between gap-2 rounded px-1 py-0.5 text-left text-[12px] hover:bg-raised"
                >
                  <span className="text-ink">
                    #{a.id} <span className="text-ink-3">gen {a.generation} · {a.archetype}</span>
                  </span>
                  <span className="text-ink-3 num">{a.died === null ? 'alive' : `† ${integer(a.died)}`}</span>
                </button>
              </li>
            ))}
          </ol>
        ) : (
          <div className="text-[12px] text-ink-3">No ancestors: this organism was seeded directly.</div>
        )}
      </Section>
    </div>
  )
}

function Living({ detail, meta }: { detail: LivingOrganism; meta: Meta | null }) {
  const [tab, setTab] = useState<'body' | 'genome' | 'senses'>('body')
  const gradient = Math.hypot(...detail.sensed.gradient)
  const morphology = Object.entries(detail.genome.morphology).sort((a, b) => b[1] - a[1])
  return (
    <>
      <div className="space-y-2 px-3 pb-3">
        <Meter
          label="Energy (mark: needed to reproduce)"
          value={detail.energy}
          max={detail.energy_capacity}
          marker={detail.reproduction_need}
          text={`${number(detail.energy)} / ${number(detail.energy_capacity)}`}
        />
        <Meter label="Body grown" value={detail.health} max={1} text={percent(detail.health)} tone="violet" />
        <Meter
          label="Age"
          value={detail.age}
          max={detail.lifespan_limit}
          text={`${integer(detail.age)} / ${integer(detail.lifespan_limit)} ticks`}
          tone="amber"
        />
        {detail.healing && <Badge tone="warn">Regenerating after damage</Badge>}
      </div>

      <Tabs
        label="Organism detail"
        value={tab}
        onChange={setTab}
        tabs={[
          { id: 'body', label: 'Cells' },
          { id: 'genome', label: 'Genome' },
          { id: 'senses', label: 'Senses & fitness' },
        ]}
      />

      {tab === 'body' && (
        <>
          <Section heading="Cellular state">
            <Row label="Living cells" value={detail.cells.alive} />
            <Row label="Mass" value={number(detail.mass)} />
            <div className="mt-1.5 text-[11.5px] text-ink-2">Hidden channels, mean across cells</div>
            <div className="mt-1 grid grid-cols-8 gap-0.5">
              {detail.cells.hidden_mean.map((value, i) => (
                <div key={i} title={`channel ${i + 1}: mean ${number(value)}, spread ${number(detail.cells.hidden_std[i])}`}>
                  <div className="h-5 rounded" style={{ background: channelColour(value) }} />
                  <div className="text-center text-[9.5px] text-ink-3 num">{(Math.abs(value) < 0.05 ? 0 : value).toFixed(1)}</div>
                </div>
              ))}
            </div>
          </Section>
          <Section heading="Interactions">
            {detail.interactions.length ? (
              <ul className="space-y-1">
                {detail.interactions
                  .slice()
                  .reverse()
                  .map((item, i) => (
                    <li key={i} className="flex gap-2 text-[12px]">
                      <span className="w-12 shrink-0 text-right text-ink-3 num">{integer(item.step)}</span>
                      <span className="text-ink">{item.text}</span>
                    </li>
                  ))}
              </ul>
            ) : (
              <div className="text-[12px] text-ink-3">Nothing notable has happened to it yet.</div>
            )}
          </Section>
        </>
      )}

      {tab === 'genome' && (
        <>
          <Section heading="Body plan genes">
            {morphology.map(([name, weight]) => (
              <div key={name} className="flex items-center gap-2 py-0.5 text-[12px]">
                <span className="w-20 shrink-0 text-ink-2">{title(name)}</span>
                <span className="h-1.5 flex-1 overflow-hidden rounded-full bg-raised">
                  <span
                    className="block h-full rounded-full"
                    style={{ width: percent(weight, 1), background: speciesColour(meta?.archetypes.find((a) => a.name === name)?.hue ?? 190) }}
                  />
                </span>
                <span className="w-9 text-right text-ink num">{percent(weight)}</span>
              </div>
            ))}
          </Section>
          <Section heading="Heritable traits">
            {meta?.traits.map((trait) => {
              const value = detail.genome[trait.name as 'size']
              const share = (value - trait.low) / (trait.high - trait.low)
              return (
                <div key={trait.name} className="py-1 text-[12px]" title={trait.description}>
                  <div className="flex justify-between">
                    <span className="text-ink-2">{title(trait.name)}</span>
                    <span className="text-ink num">{number(value)}</span>
                  </div>
                  <div className="relative mt-1 h-1 rounded-full bg-raised">
                    <span className="absolute -top-[3px] size-2.5 -translate-x-1/2 rounded-full bg-accent ring-2 ring-surface" style={{ left: percent(share, 1) }} />
                  </div>
                  <div className="mt-1 flex justify-between text-[10px] text-ink-3 num">
                    <span>{trait.low}</span>
                    <span>{trait.high}</span>
                  </div>
                </div>
              )
            })}
          </Section>
        </>
      )}

      {tab === 'senses' && (
        <>
          <Section heading="What it senses">
            <Row label="Resource underneath" value={number(detail.sensed.resource)} />
            <Row label="Resource gradient" value={number(gradient)} />
            <Row label="Local temperature" value={number(detail.sensed.temperature)} />
            <Row label="Biomass nearby" value={number(detail.sensed.biomass)} />
          </Section>
          <Section heading="Fitness so far">
            <Row label="Offspring" value={detail.fitness.offspring} />
            <Row label="Food intake per unit mass" value={number(detail.fitness.food_per_mass)} />
            <Row label="Net energy rate" value={`${detail.fitness.net_energy_rate >= 0 ? '+' : ''}${number(detail.fitness.net_energy_rate)}`} />
            <Row label="Speed" value={`${number(detail.speed)} cells/tick`} />
          </Section>
        </>
      )}
    </>
  )
}

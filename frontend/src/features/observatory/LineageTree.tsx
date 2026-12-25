/** Genealogy of everything alive: one line per organism, from its birth to its death or to now. */
import { useMemo, useState } from 'react'
import { useSize } from '../../hooks/useSize'
import { integer, speciesColour } from '../../lib/format'
import type { Analytics, SpeciesInfo } from '../../types/api'

type Node = Analytics['lineage'][number]

/** Rows in family order: each organism is followed by its descendants, eldest first. */
function familyOrder(nodes: Node[]) {
  const known = new Set(nodes.map((n) => n.id))
  const children = new Map<number, Node[]>()
  const roots: Node[] = []
  for (const node of nodes) {
    if (known.has(node.parent)) children.set(node.parent, [...(children.get(node.parent) ?? []), node])
    else roots.push(node)
  }
  const order: Node[] = []
  const stack = [...roots].sort((a, b) => b.born - a.born)
  while (stack.length) {
    const node = stack.pop()!
    order.push(node)
    stack.push(...[...(children.get(node.id) ?? [])].sort((a, b) => b.born - a.born))
  }
  return order
}

export function LineageTree({
  nodes,
  species,
  step,
  onPick,
}: {
  nodes: Node[]
  species: SpeciesInfo[]
  step: number
  onPick: (id: number) => void
}) {
  const [ref, { width }] = useSize<HTMLDivElement>()
  const [hover, setHover] = useState<number | null>(null)
  const order = useMemo(() => familyOrder(nodes), [nodes])
  const rows = new Map(order.map((n, i) => [n.id, i]))
  const hues = new Map(species.map((s) => [s.id, s.hue]))
  const names = new Map(species.map((s) => [s.id, s.name]))

  const row = Math.max(4, Math.min(12, 420 / Math.max(order.length, 1)))
  const height = order.length * row + 24
  const first = order.reduce((earliest, n) => Math.min(earliest, n.born), step)
  const x = (t: number) => 6 + ((t - first) / Math.max(step - first, 1)) * Math.max(width - 12, 1)
  const y = (i: number) => 4 + i * row + row / 2
  const shown = order.find((n) => n.id === hover)

  if (!order.length) return <p className="text-[12px] text-ink-3">No organisms to trace.</p>
  return (
    <div ref={ref}>
      <div className="h-5 text-[12px] text-ink-2 num" aria-live="polite">
        {shown
          ? `#${shown.id} ${names.get(shown.species) ?? ''} · generation ${shown.generation} · born tick ${integer(shown.born)} · ${
              shown.alive ? 'alive' : `died tick ${integer(shown.died ?? step)}`
            }`
          : `${integer(order.length)} organisms: the living and their ancestors. Hover a line; click to inspect it.`}
      </div>
      <div className="max-h-[520px] overflow-y-auto">
        {width > 0 && (
          <svg width={width} height={height} role="img" aria-label="Lineage tree of the living organisms" onPointerLeave={() => setHover(null)}>
            {order.map((n, i) => {
              const colour = speciesColour(hues.get(n.species) ?? 190)
              const parent = rows.get(n.parent)
              const end = x(n.alive ? step : (n.died ?? step))
              return (
                <g
                  key={n.id}
                  opacity={hover === n.id ? 1 : n.alive ? 0.95 : 0.45}
                  className="cursor-pointer"
                  onPointerEnter={() => setHover(n.id)}
                  onClick={() => onPick(n.id)}
                >
                  <rect x={x(n.born)} y={y(i) - row / 2} width={Math.max(end - x(n.born), 8)} height={row} fill="transparent" />
                  {parent !== undefined && <line x1={x(n.born)} x2={x(n.born)} y1={y(parent)} y2={y(i)} stroke={colour} strokeWidth={1} />}
                  <line x1={x(n.born)} x2={Math.max(end, x(n.born) + 1.5)} y1={y(i)} y2={y(i)} stroke={colour} strokeWidth={hover === n.id ? 3 : n.alive ? 2 : 1.25} />
                  {n.alive && <circle cx={end} cy={y(i)} r={2} fill={colour} />}
                </g>
              )
            })}
          </svg>
        )}
      </div>
      <div className="flex justify-between text-[10px] text-ink-3 num">
        <span>tick {integer(first)}</span>
        <span>now, tick {integer(step)}</span>
      </div>
    </div>
  )
}

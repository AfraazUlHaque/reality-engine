import { useState } from 'react'
import { useUi } from '../../app/store'
import { integer, title } from '../../lib/format'
import type { EventKind, SimEvent } from '../../types/api'

const COLOURS: Record<EventKind, string> = {
  birth: '#e6e6e3',
  death: '#8b95ab',
  predation: '#eb6263',
  regeneration: '#3ec46d',
  speciation: '#9887ef',
  extinction: '#e24d8b',
  milestone: '#e7ebf3',
  disturbance: '#e9b44c',
}

const FILTERS: Array<{ id: string; label: string; kinds: EventKind[] }> = [
  { id: 'highlights', label: 'Highlights', kinds: ['speciation', 'extinction', 'regeneration', 'predation', 'disturbance', 'milestone'] },
  { id: 'all', label: 'Everything', kinds: [] },
  { id: 'life', label: 'Births & deaths', kinds: ['birth', 'death'] },
  { id: 'hunt', label: 'Predation', kinds: ['predation'] },
  { id: 'heal', label: 'Regeneration', kinds: ['regeneration'] },
]

export function EventFeed({ events, onFocus }: { events: SimEvent[]; onFocus: (x: number, y: number) => void }) {
  const select = useUi((s) => s.select)
  const [filter, setFilter] = useState('highlights')
  const kinds = FILTERS.find((f) => f.id === filter)!.kinds
  const shown = events
    .filter((e) => !kinds.length || kinds.includes(e.kind))
    .slice(-120)
    .reverse()

  return (
    <div>
      <div role="group" aria-label="Filter events" className="flex flex-wrap gap-1.5 px-4 py-3">
        {FILTERS.map((f) => (
          <button
            key={f.id}
            type="button"
            aria-pressed={f.id === filter}
            onClick={() => setFilter(f.id)}
            className={`cursor-pointer rounded-md border px-2 py-0.5 text-[11.5px] font-medium ${
              f.id === filter ? 'border-accent/50 bg-accent/[0.14] text-accent' : 'border-line text-ink-3 hover:border-line-strong hover:text-ink'
            }`}
          >
            {f.label}
          </button>
        ))}
      </div>
      {shown.length === 0 ? (
        <div className="px-3 py-6 text-center text-[12.5px] text-ink-3">
          Nothing of this kind yet. Press play and watch.
        </div>
      ) : (
        <ul className="pb-2">
          {shown.map((event) => (
            <li key={event.seq}>
              <button
                type="button"
                className="flex w-full cursor-pointer gap-2.5 px-4 py-2 text-left transition hover:bg-white/[0.05]"
                onClick={() => {
                  if (event.ids[0] !== undefined) select(event.ids[0])
                  if (event.x >= 0) onFocus(event.x, event.y)
                }}
              >
                <span className="mt-1.5 size-2 shrink-0 rounded-full" style={{ background: COLOURS[event.kind] }} />
                <span className="min-w-0 flex-1">
                  <span className="block text-[12.5px] leading-snug text-ink">{event.message}</span>
                  <span className="text-[10.5px] text-ink-3 num">
                    {title(event.kind)} · tick {integer(event.step)}
                  </span>
                </span>
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}

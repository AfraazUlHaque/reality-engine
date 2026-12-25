/** One universe of a multiverse, drawn live. */
import { Badge } from '../../components/ui'
import { useUniverseStream } from '../../hooks/useUniverseStream'
import { integer } from '../../lib/format'
import type { MultiverseMember } from '../../types/research'
import { WorldCanvas } from '../universe/WorldCanvas'
import { describeChanges } from './variants'

export function MemberView({
  member,
  colour,
  onInspect,
}: {
  member: MultiverseMember
  colour: string
  onInspect: (organism: number | null) => void
}) {
  const stream = useUniverseStream(member.id)
  const header = stream.header?.kind === 'life' ? stream.header : null

  return (
    <figure className="panel m-0 min-w-0 overflow-hidden">
      <figcaption className="flex items-center gap-2 px-3 py-2">
        <span className="size-2.5 shrink-0 rounded-full" style={{ background: colour }} />
        <span className="min-w-0 flex-1">
          <span className="block truncate text-[13px] font-medium">{member.variant.label}</span>
          <span className="block truncate text-[11px] text-ink-3">{describeChanges(member.variant.changes)}</span>
        </span>
        {header ? (
          <span className="text-right text-[11px] leading-tight text-ink-3 num">
            <span className="block text-[13px] text-ink">{integer(header.organisms.length)} alive</span>
            tick {integer(header.step)}
          </span>
        ) : (
          <Badge tone="warn">{stream.status}</Badge>
        )}
      </figcaption>
      <div className="relative aspect-square">
        <WorldCanvas
          subscribe={stream.subscribe}
          selected={null}
          brushRadius={null}
          crosshair={false}
          label={`Universe ${member.variant.label}. Click an organism to inspect it.`}
          onAct={(_x, _y, organism) => onInspect(organism)}
        />
      </div>
    </figure>
  )
}

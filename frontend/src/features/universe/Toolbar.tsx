import { useUi } from '../../app/store'
import { IconButton } from '../../components/ui'
import { title } from '../../lib/format'
import type { Meta } from '../../types/api'
import { hasBrush, TOOLS } from './tools'

export function Toolbar({ meta, onGlobal }: { meta: Meta | null; onGlobal: (kind: 'drought' | 'heatwave' | 'cull') => void }) {
  const tool = useUi((s) => s.tool)
  const radius = useUi((s) => s.radius)
  const archetype = useUi((s) => s.archetype)
  const set = useUi((s) => s.set)

  return (
    <div className="flex items-start gap-2">
      <div role="toolbar" aria-label="Experiment tools" aria-orientation="vertical" className="glass flex flex-col gap-px rounded-lg p-0.5">
        {TOOLS.map((t) => (
          <IconButton key={t.id} label={t.label} shortcut={t.key} side="right" icon={t.icon} active={tool === t.id} onClick={() => set({ tool: t.id })} />
        ))}
        <div className="mx-1 h-px bg-line" />
        <IconButton label="Drought: regrowth falls to 10% for 400 ticks" side="right" icon="drought" onClick={() => onGlobal('drought')} />
        <IconButton label="Heat wave: +0.4 temperature for 300 ticks" side="right" icon="heat" onClick={() => onGlobal('heatwave')} />
        <IconButton label="Plague: removes about half of all organisms" side="right" icon="plague" onClick={() => onGlobal('cull')} />
      </div>

      {(hasBrush(tool) || tool === 'seed') && (
        <div className="glass w-56 rounded-lg p-3 text-[12px]">
          {hasBrush(tool) && (
            <label className="block">
              <span className="flex justify-between text-ink-2">
                Brush radius <span className="text-ink num">{radius}</span>
              </span>
              <input
                type="range"
                className="w-full"
                min={2}
                max={24}
                value={radius}
                style={{ '--fill': `${((radius - 2) / 22) * 100}%` } as React.CSSProperties}
                onChange={(e) => set({ radius: Number(e.target.value) })}
              />
            </label>
          )}
          {tool === 'seed' && (
            <label className="block">
              <span className="text-ink-2">Body plan</span>
              <select
                value={archetype}
                onChange={(e) => set({ archetype: e.target.value })}
                className="mt-1 w-full cursor-pointer rounded-md border border-line bg-raised px-1.5 py-1 text-ink"
              >
                {meta?.archetypes.map((a) => (
                  <option key={a.name} value={a.name}>
                    {title(a.name)}
                  </option>
                ))}
              </select>
              <span className="mt-1.5 block text-[11px] leading-snug text-ink-3">
                {meta?.archetypes.find((a) => a.name === archetype)?.description}
              </span>
            </label>
          )}
        </div>
      )}
    </div>
  )
}

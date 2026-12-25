/** The live universe: canvas, tools, transport and the side panels. */
import { lazy, Suspense, useCallback, useEffect, useRef, useState } from 'react'
import { remember, useUi } from '../../app/store'
import { Badge, Button, ConfirmButton, ErrorNote, IconButton, Spinner, Stat, Tabs } from '../../components/ui'
import { useHotkeys } from '../../hooks/useHotkeys'
import { useMeta } from '../../hooks/useMeta'
import { useUniverseStream } from '../../hooks/useUniverseStream'
import { integer, number, percent, title } from '../../lib/format'
import { api, errorMessage } from '../../services/api'
import type { Meta, ReactionHeader, UniverseSummary } from '../../types/api'
import { EventFeed } from './EventFeed'
import { Inspector } from './Inspector'
import { NewUniverseDialog } from './NewUniverseDialog'
import { Onboarding } from './Onboarding'
import { StatsPanel } from './StatsPanel'
import { Toolbar } from './Toolbar'
import { hasBrush, TOOLS } from './tools'
import { Transport } from './Transport'
import { WorldCanvas, type CanvasHandle, type CanvasProps } from './WorldCanvas'

// Three.js is only downloaded when someone asks for the 3D view.
const World3D = lazy(() => import('./World3D'))

const REAGENT_RADIUS = 5

let creating: Promise<void> | null = null

/** Create the first universe once, even if two renders ask at the same time. */
function createFirstUniverse() {
  creating ??= (async () => {
    const universe = await api.createUniverse({ preset: 'genesis', name: 'Genesis' })
    await api.control(universe.id, { action: 'play', speed: 10 })
    useUi.getState().setUniverse(universe.id)
  })().finally(() => {
    creating = null
  })
  return creating
}

export default function UniversePage() {
  const universeId = useUi((s) => s.universeId)
  const [universes, setUniverses] = useState<UniverseSummary[]>([])
  const [problem, setProblem] = useState<string | null>(null)
  const [attempt, setAttempt] = useState(0)
  const { meta, error: metaError, retry: retryMeta } = useMeta()

  const refresh = useCallback(async () => {
    const list = await api.universes()
    setUniverses(list)
    return list
  }, [])

  useEffect(() => {
    let live = true
    const ensure = async () => {
      try {
        const list = await api.universes()
        if (!live) return
        setUniverses(list)
        setProblem(null)
        const current = useUi.getState().universeId
        if (current && list.some((u) => u.id === current)) return
        if (list.length) useUi.getState().setUniverse(list[0]!.id)
        else {
          await createFirstUniverse()
          if (live) await refresh()
        }
      } catch (e) {
        if (live) setProblem(errorMessage(e))
      }
    }
    void ensure()
    const timer = window.setInterval(() => {
      api.universes().then(
        (list) => live && setUniverses(list),
        () => undefined, // the stream status already reports a lost server
      )
    }, 4000)
    return () => {
      live = false
      window.clearInterval(timer)
    }
  }, [attempt, refresh])

  const retry = useCallback(() => setAttempt((n) => n + 1), [])

  // The server takes a while to load its libraries; keep asking instead of giving up.
  useEffect(() => {
    if (!problem) return
    const timer = window.setTimeout(retry, 2000)
    return () => window.clearTimeout(timer)
  }, [problem, retry])

  if (problem || metaError) {
    return (
      <div className="grid h-full place-items-center p-6">
        <ErrorNote
          message={problem ?? metaError!}
          onRetry={() => {
            retryMeta()
            retry()
          }}
        />
      </div>
    )
  }
  if (!universeId || !meta || !universes.some((u) => u.id === universeId)) {
    return <Spinner label="Preparing a universe" />
  }
  return <Explorer key={universeId} universeId={universeId} universes={universes} meta={meta} refresh={refresh} onMissing={retry} />
}

interface ExplorerProps {
  universeId: string
  universes: UniverseSummary[]
  meta: Meta
  refresh: () => Promise<UniverseSummary[]>
  onMissing: () => void
}

type Panel = 'inspect' | 'events' | 'stats'

function Explorer({ universeId, universes, meta, refresh, onMissing }: ExplorerProps) {
  const { header, events, vitals, status, subscribe } = useUniverseStream(universeId)
  const canvas = useRef<CanvasHandle>(null)
  const tool = useUi((s) => s.tool)
  const radius = useUi((s) => s.radius)
  const selected = useUi((s) => s.selectedId)
  const bodyView = useUi((s) => s.bodyView)
  const notify = useUi((s) => s.notify)
  const set = useUi((s) => s.set)
  const [panel, setPanel] = useState<Panel>('inspect')
  const [dialog, setDialog] = useState(false)
  const [tilted, setTilted] = useState(false)
  const [onboarding, setOnboarding] = useState(() => remember.read('onboarded') === null)
  const [seenSelection, setSeenSelection] = useState(selected)
  if (selected !== seenSelection) {
    setSeenSelection(selected)
    if (selected !== null) setPanel('inspect')
  }

  const life = header?.kind === 'life' ? header : null
  const reaction = header?.kind === 'reaction' ? header : null
  const current = universes.find((u) => u.id === universeId)

  useEffect(() => {
    if (status === 'missing') onMissing()
  }, [status, onMissing])

  const attempt = async (action: () => Promise<unknown>) => {
    try {
      await action()
    } catch (e) {
      notify(errorMessage(e), 'error')
    }
  }

  const control = (action: string, extra: { speed?: number } = {}) => attempt(() => api.control(universeId, { action, ...extra }))
  const toggle = () => control(header?.playing ? 'pause' : 'play')
  const reset = () =>
    attempt(async () => {
      await api.reset(universeId)
      useUi.getState().select(null)
      notify('Universe rewound to its starting state')
    })

  const act = (x: number, y: number, organism: number | null) =>
    attempt(async () => {
      if (reaction) {
        await api.intervene(universeId, { kind: 'perturb', x, y, radius: REAGENT_RADIUS })
        return
      }
      const { select, archetype } = useUi.getState()
      if (tool === 'select') select(organism)
      else if (tool === 'wound') {
        await api.intervene(universeId, organism === null ? { kind: 'damage', x, y, radius: 4 } : { kind: 'damage', organism_id: organism })
        if (organism !== null) select(organism)
      } else if (tool === 'seed') await api.intervene(universeId, { kind: 'spawn', x, y, archetype })
      else await api.intervene(universeId, { kind: tool === 'rock' ? 'wall' : tool, x, y, radius })
    })

  const globalEvent = (kind: 'drought' | 'heatwave' | 'cull') =>
    attempt(async () => {
      const result = await api.intervene(universeId, { kind })
      notify(kind === 'cull' ? `Plague removed ${result.affected} organisms` : `${title(kind)} began`)
    })

  const remove = () =>
    attempt(async () => {
      await api.deleteUniverse(universeId)
      const list = await refresh()
      useUi.getState().setUniverse(list[0]?.id ?? null)
      onMissing()
    })

  const flipView = () => set({ bodyView: bodyView === 'rgba' ? 'hidden' : 'rgba' })
  const focus = (x: number, y: number) => canvas.current?.focusOn(x, y)

  useHotkeys({
    ' ': toggle,
    '.': () => control('step'),
    ...Object.fromEntries(TOOLS.map((t) => [t.key.toLowerCase(), () => set({ tool: t.id })])),
    h: flipView,
    '3': () => setTilted((t) => !t),
    '+': () => canvas.current?.zoomBy(1.4),
    '=': () => canvas.current?.zoomBy(1.4),
    '-': () => canvas.current?.zoomBy(1 / 1.4),
    '0': () => canvas.current?.resetView(),
    ArrowLeft: () => canvas.current?.pan(-1, 0),
    ArrowRight: () => canvas.current?.pan(1, 0),
    ArrowUp: () => canvas.current?.pan(0, -1),
    ArrowDown: () => canvas.current?.pan(0, 1),
    Escape: () => {
      useUi.getState().select(null)
      set({ tool: 'select' })
    },
  })

  const surface: CanvasProps = {
    subscribe,
    selected,
    brushRadius: reaction ? REAGENT_RADIUS : hasBrush(tool) ? radius : null,
    crosshair: Boolean(reaction) || tool !== 'select',
    label: life
      ? `Universe view with ${life.organisms.length} organisms at tick ${life.step}. Press V, W, O, B, M, K or E to choose a tool.`
      : reaction
        ? 'Reaction chamber view. Click to add reagent.'
        : 'Universe view, connecting',
    onAct: act,
  }

  return (
    <div className="flex h-full min-h-0 flex-col">
      <header className="flex min-h-[68px] flex-wrap items-center gap-x-3 gap-y-2 border-b border-line bg-surface px-5 py-2">
        <h1 className="mr-1 font-display text-[19px] leading-tight">Universe</h1>
        <select
          aria-label="Universe"
          value={universeId}
          onChange={(e) => useUi.getState().setUniverse(e.target.value)}
          className="h-8 max-w-60 cursor-pointer rounded-md border border-line-strong bg-raised px-2.5 text-[13px] font-medium"
        >
          {universes.map((u) => (
            <option key={u.id} value={u.id}>
              {u.name}
              {u.group ? ' (multiverse)' : ''}
            </option>
          ))}
        </select>
        <Button icon="plus" onClick={() => setDialog(true)}>
          New universe
        </Button>
        <ConfirmButton label="Delete" confirm="Confirm delete" onConfirm={remove} />

        <div className="ml-auto flex flex-wrap items-center gap-x-7 gap-y-2">
          {life && (
            <>
              <Stat label="Population" value={<span className="num">{integer(life.stats.population ?? 0)}</span>} />
              <Stat label="Species" value={<span className="num">{integer(life.stats.species ?? 0)}</span>} />
              <Stat label="Temperature" value={<span className="num">{number(life.temperature)}</span>} />
              <div className="flex items-center gap-1 text-[12px] text-ink-2">
                <span className="eyebrow pr-1">Export</span>
                <a className="px-1.5 py-1 underline decoration-line-strong underline-offset-4 hover:text-ink hover:decoration-ink-2" href={`/api/universes/${universeId}/export?format=csv`} download>
                  CSV
                </a>
                <a className="px-1.5 py-1 underline decoration-line-strong underline-offset-4 hover:text-ink hover:decoration-ink-2" href={`/api/universes/${universeId}/export?format=json`} download>
                  JSON
                </a>
                <a className="px-1.5 py-1 underline decoration-line-strong underline-offset-4 hover:text-ink hover:decoration-ink-2" href={`/api/reports/universe/${universeId}?format=pdf`} download>
                  Report
                </a>
              </div>
            </>
          )}
          {reaction && <ReactionStats header={reaction} />}
        </div>
      </header>

      <div className="flex min-h-0 flex-1 max-md:flex-col max-md:overflow-y-auto">
        <div className="relative min-h-0 min-w-0 flex-1 overflow-clip bg-bg max-md:min-h-[70vh] max-md:flex-none">
          {tilted ? (
            <Suspense fallback={<Spinner label="Loading the 3D view" />}>
              <World3D ref={canvas} {...surface} />
            </Suspense>
          ) : (
            <WorldCanvas ref={canvas} {...surface} />
          )}

          {!reaction && (
            <div className="absolute top-3 left-3">
              <Toolbar meta={meta} onGlobal={globalEvent} />
            </div>
          )}
          {reaction && (
            <div className="glass absolute top-3 left-3 rounded-lg px-3 py-2 text-[12px] text-ink-2">Click the dish to add reagent</div>
          )}

          <div className="glass absolute top-3 right-3 flex gap-px rounded-lg p-0.5">
            {!reaction && (
              <IconButton
                label={bodyView === 'rgba' ? 'Show hidden cell state' : 'Show appearance'}
                shortcut="H"
                side="bottom"
                icon="eye"
                active={bodyView === 'hidden'}
                onClick={flipView}
              />
            )}
            <IconButton
              label={tilted ? 'Flat map' : '3D view'}
              shortcut="3"
              side="bottom"
              icon="cube"
              active={tilted}
              onClick={() => setTilted((t) => !t)}
            />
            <IconButton label="Zoom in" shortcut="+" side="bottom" icon="plus" onClick={() => canvas.current?.zoomBy(1.4)} />
            <IconButton label="Zoom out" shortcut="-" side="bottom" icon="minus" onClick={() => canvas.current?.zoomBy(1 / 1.4)} />
            <IconButton label="Fit the whole universe" shortcut="0" side="bottom" icon="target" onClick={() => canvas.current?.resetView()} />
          </div>

          {life && life.disturbances.length > 0 && (
            <div className="pointer-events-none absolute top-3 left-1/2 flex -translate-x-1/2 gap-2">
              {life.disturbances.map((d, i) => (
                <span key={i} className="glass rounded-md px-1">
                  <Badge tone="warn">
                    {title(d.kind)} · {integer(d.remaining)} ticks left
                  </Badge>
                </span>
              ))}
            </div>
          )}

          <div className="absolute bottom-3 left-1/2 -translate-x-1/2">
            <Transport
              playing={header?.playing ?? current?.playing ?? false}
              speed={header?.speed ?? current?.speed ?? 10}
              rate={header?.rate ?? 0}
              step={header?.step ?? current?.step ?? 0}
              disabled={status !== 'open'}
              onToggle={toggle}
              onStep={() => control('step')}
              onReset={reset}
              onSpeed={(speed) => control('speed', { speed })}
            />
          </div>

          {life && life.organisms.length === 0 && (
            <div className="glass absolute top-1/2 left-1/2 w-72 -translate-x-1/2 -translate-y-1/2 rounded-xl p-4 text-center text-[13px]">
              <div className="font-display text-[16px]">Extinction</div>
              <p className="mt-1 text-ink-2">Nothing is left alive. Rewind, or seed a new organism with the O tool.</p>
              <Button className="mt-2" icon="reset" onClick={reset}>
                Rewind
              </Button>
            </div>
          )}

          {(status !== 'open' || !header) && (
            <div className="absolute inset-0 grid place-items-center bg-bg/70">
              <Spinner label={status === 'reconnecting' ? 'Connection lost, trying again' : 'Connecting to the universe'} />
            </div>
          )}

          {onboarding && life && (
            <div className="absolute right-3 bottom-20 z-30">
              <Onboarding
                onDone={() => {
                  remember.write('onboarded', '1')
                  setOnboarding(false)
                }}
              />
            </div>
          )}
        </div>

        <aside className="flex min-h-0 w-[280px] shrink-0 flex-col overflow-hidden border-l border-line bg-surface max-md:min-h-[420px] max-md:w-full xl:w-[356px]">
          {reaction ? (
            <ReactionNotes header={reaction} />
          ) : (
            <>
              <Tabs
                label="Panels"
                value={panel}
                onChange={setPanel}
                tabs={[
                  { id: 'inspect', label: 'Inspector' },
                  { id: 'events', label: 'Events' },
                  { id: 'stats', label: 'Statistics' },
                ]}
              />
              <div className="min-h-0 flex-1 overflow-y-auto">
                {panel === 'inspect' && <Inspector universeId={universeId} meta={meta} onFocus={focus} />}
                {panel === 'events' && <EventFeed events={events} onFocus={focus} />}
                {panel === 'stats' && life && <StatsPanel header={life} vitals={vitals} />}
              </div>
            </>
          )}
        </aside>
      </div>

      {dialog && (
        <NewUniverseDialog
          meta={meta}
          onClose={() => setDialog(false)}
          onCreated={async (universe) => {
            setDialog(false)
            await attempt(async () => {
              await api.control(universe.id, { action: 'play' })
              await refresh()
              useUi.getState().setUniverse(universe.id)
            })
          }}
        />
      )}
    </div>
  )
}

function ReactionStats({ header }: { header: ReactionHeader }) {
  const s = header.summary
  return (
    <>
      <Stat label="Pattern" value={title(s.pattern)} />
      <Stat label="Feed" value={<span className="num">{s.feed}</span>} />
      <Stat label="Kill" value={<span className="num">{s.kill}</span>} />
    </>
  )
}

function ReactionNotes({ header }: { header: ReactionHeader }) {
  const s = header.summary
  return (
    <div className="overflow-y-auto p-4 text-[13px] leading-relaxed text-ink-2">
      <h2 className="font-display text-[15px] text-ink">Reaction chamber</h2>
      <p className="mt-2">
        Two chemicals diffuse and react. Nothing here is alive: the patterns come from the Gray-Scott equations alone, a
        useful control case for the AI Scientist because the true law is known exactly.
      </p>
      <pre className="mt-3 rounded-lg bg-bg/70 p-3 font-mono text-[12px] text-ink">
        {`du/dt = 0.16 ∇²u − u w² + F (1 − u)\ndw/dt = 0.08 ∇²w + u w² − (F + k) w`}
      </pre>
      <div className="mt-3 grid grid-cols-2 gap-3">
        <Stat label="Mean u" value={<span className="num">{number(s.mean_u)}</span>} />
        <Stat label="Mean w" value={<span className="num">{number(s.mean_v)}</span>} />
        <Stat label="Patterned area" value={<span className="num">{percent(s.coverage)}</span>} />
      </div>
    </div>
  )
}

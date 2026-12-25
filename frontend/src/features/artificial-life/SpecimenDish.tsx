/** One body in a dish, grown by the cell rule here in the browser. */
import { useCallback, useEffect, useRef, useState, type PointerEvent } from 'react'
import { LineChart } from '../../components/charts/LineChart'
import { inputClass } from '../../components/form'
import { Button, Slider, Stat } from '../../components/ui'
import type { Cells } from '../../hooks/useCellRule'
import { number, percent, title } from '../../lib/format'
import { cellMass, mulberry32, seedState, shapeError, stepCells, wound, type CellRule, type CellSettings } from '../../lib/nca'
import { paintState, paintTarget, type CellView } from '../../lib/paintCells'
import type { ArchetypeInfo } from '../../types/api'

const DEFAULTS: CellSettings = { fireRate: 0.5, gain: 1, rotationDeg: 0, noise: 0 }
const STEPS_PER_SECOND = 20
const KEPT = 400
const CANVAS = 480

const fresh = (rule: CellRule) => ({
  state: seedState(rule),
  random: mulberry32(1),
  step: 0,
  masses: [0] as number[],
  wound: null as null | { massBefore: number; at: number; recoveredAfter: number | null },
})

type Specimen = ReturnType<typeof fresh>

function Target({ target, patch, label }: { target: Uint8Array; patch: number; label: string }) {
  const ref = useRef<HTMLCanvasElement>(null)
  useEffect(() => paintTarget(ref.current!, patch, target), [target, patch])
  return (
    <figure className="m-0">
      <canvas ref={ref} width={80} height={80} className="bg-black" aria-label={`Trained body plan: ${label}`} role="img" />
      <figcaption className="mt-0.5 text-center text-[11px] text-ink-3">{label}</figcaption>
    </figure>
  )
}

export function SpecimenDish({ cells, archetypes }: { cells: Cells; archetypes: ArchetypeInfo[] }) {
  const { rule, targets } = cells
  const canvas = useRef<HTMLCanvasElement>(null)
  const specimen = useRef<Specimen | null>(null)
  const pressing = useRef(false)
  const [primary, setPrimary] = useState(0)
  const [secondary, setSecondary] = useState(1)
  const [share, setShare] = useState(0)
  const [settings, setSettings] = useState(DEFAULTS)
  const [view, setView] = useState<CellView>('colour')
  const [brush, setBrush] = useState(3)
  const [playing, setPlaying] = useState(true)
  const [readout, setReadout] = useState({ step: 0, mass: 1, error: 0, masses: [0], wound: null as Specimen['wound'] })

  const current = () => (specimen.current ??= fresh(rule))

  const genes = useCallback(() => {
    const out = new Array<number>(rule.genes).fill(0)
    out[primary]! += 1 - share
    out[secondary]! += share
    return out
  }, [rule.genes, primary, secondary, share])

  const show = useCallback(() => {
    const s = current()
    if (canvas.current) paintState(canvas.current, rule, s.state, view)
    const target = share < 0.5 ? targets[primary]! : targets[secondary]!
    setReadout({
      step: s.step,
      mass: cellMass(rule, s.state),
      error: shapeError(rule, s.state, target),
      masses: [...s.masses],
      wound: s.wound && { ...s.wound },
    })
    // `current` only reads a ref.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [rule, view, targets, primary, secondary, share])

  const advance = useCallback(() => {
    const s = current()
    s.state = stepCells(rule, s.state, genes(), settings, s.random)
    s.step += 1
    const mass = cellMass(rule, s.state)
    s.masses.push(mass)
    if (s.masses.length > KEPT) s.masses.shift()
    const w = s.wound
    // The simulator's own definition of having healed: 90% of the mass, not before 8 ticks.
    if (w && w.recoveredAfter === null && s.step - w.at > 8 && mass >= 0.9 * w.massBefore) w.recoveredAfter = s.step - w.at
    show()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [rule, genes, settings, show])

  useEffect(() => {
    show()
  }, [show])

  useEffect(() => {
    if (!playing) return
    const timer = window.setInterval(advance, 1000 / STEPS_PER_SECOND)
    return () => window.clearInterval(timer)
  }, [playing, advance])

  const hurt = (cx: number, cy: number, radius: number) => {
    const s = current()
    const before = cellMass(rule, s.state)
    const next = wound(rule, s.state, cx, cy, radius)
    if (cellMass(rule, next) >= before) return
    const open = s.wound && s.wound.recoveredAfter === null ? s.wound.massBefore : null
    s.wound = { massBefore: open ?? before, at: s.step, recoveredAfter: null }
    s.state = next
    show()
  }

  const pointerWound = (e: PointerEvent<HTMLCanvasElement>) => {
    const box = e.currentTarget.getBoundingClientRect()
    hurt(((e.clientX - box.left) / box.width) * rule.patch, ((e.clientY - box.top) / box.height) * rule.patch, brush)
  }

  const reseed = () => {
    specimen.current = fresh(rule)
    show()
  }

  const names = archetypes.map((a) => title(a.name))
  const pure = share === 0 || share === 1
  const x = readout.masses.map((_, i) => readout.step - readout.masses.length + 1 + i)
  const healing = readout.wound

  return (
    <div className="grid gap-3 lg:grid-cols-[minmax(260px,440px)_1fr]">
      <div className="panel w-full max-w-[440px] justify-self-center p-4">
        <canvas
          ref={canvas}
          width={CANVAS}
          height={CANVAS}
          role="img"
          aria-label={`Body patch of ${rule.patch} by ${rule.patch} cells at step ${readout.step}, mass ${number(readout.mass)}. Drag to cut cells away.`}
          className="block aspect-square w-full cursor-crosshair touch-none rounded-md bg-black"
          onPointerDown={(e) => {
            if (e.button !== 0) return
            e.currentTarget.setPointerCapture(e.pointerId)
            pressing.current = true
            pointerWound(e)
          }}
          onPointerMove={(e) => pressing.current && pointerWound(e)}
          onPointerUp={() => (pressing.current = false)}
          onPointerCancel={() => (pressing.current = false)}
        />
        <div className="mt-2 flex flex-wrap items-center gap-2">
          <Button variant="primary" icon={playing ? 'pause' : 'play'} onClick={() => setPlaying(!playing)}>
            {playing ? 'Pause' : 'Play'}
          </Button>
          <Button icon="step" disabled={playing} onClick={advance}>
            Step
          </Button>
          <Button icon="reset" onClick={reseed}>
            Start from one cell
          </Button>
          <label className="flex items-center gap-2 text-[12px] text-ink-3">
            Show
            <select
              className={inputClass}
              value={String(view)}
              onChange={(e) => {
                const value = e.target.value
                setView(value === 'colour' || value === 'alive' ? value : Number(value))
              }}
            >
              <option value="colour">Colour (cells 1–4)</option>
              <option value="alive">Alpha: what is alive</option>
              {Array.from({ length: rule.channels - 4 }, (_, i) => (
                <option key={i} value={i + 4}>
                  Hidden channel {i + 1}
                </option>
              ))}
            </select>
          </label>
        </div>
        {typeof view === 'number' && (
          <p className="mt-1.5 text-[11.5px] text-ink-3">
            Blue is negative, grey zero, orange positive (clipped at ±1). Nobody assigned these channels a meaning; training did.
          </p>
        )}
        <div className="mt-2 flex flex-wrap items-center gap-2 border-t border-line pt-2">
          <span className="text-[12px] text-ink-3">Wound</span>
          <Button onClick={() => hurt(rule.patch, rule.patch / 2, rule.patch / 2)}>Cut off the right side</Button>
          <Button onClick={() => hurt(rule.patch / 2, rule.patch / 2, 3)}>Punch the middle</Button>
          <label className="flex items-center gap-2 text-[12px] text-ink-3">
            Brush
            <select className={inputClass} value={brush} onChange={(e) => setBrush(Number(e.target.value))}>
              {[1.5, 3, 5].map((r) => (
                <option key={r} value={r}>
                  {r} cells
                </option>
              ))}
            </select>
          </label>
        </div>
      </div>

      <div className="space-y-3">
        <div className="panel grid grid-cols-2 gap-3 p-4 sm:grid-cols-4">
          <Stat label="Step" value={<span className="num">{readout.step}</span>} />
          <Stat label="Mass" value={<span className="num">{number(readout.mass)}</span>} hint="Summed alpha of all cells" />
          <Stat
            label="Since the last wound"
            value={
              <span className="num">
                {!healing
                  ? 'not wounded'
                  : healing.recoveredAfter !== null
                    ? `healed in ${healing.recoveredAfter} steps`
                    : `${percent(readout.mass / healing.massBefore)} of before`}
              </span>
            }
            hint="Healed means back to 90% of the mass it had before, the same rule the universe uses"
          />
          <Stat
            label="Shape error"
            value={<span className="num">{pure ? number(readout.error) : 'blend'}</span>}
            hint="Mean squared difference between the visible cells and the trained body plan"
          />
        </div>

        <div className="panel p-4">
          <h3 className="mb-1 text-[13px] font-medium">Mass over time</h3>
          <LineChart
            zero
            height={130}
            label="Mass of the body at each step"
            xLabel="step"
            x={x}
            series={[{ name: 'mass', color: 'var(--series-1)', values: readout.masses }]}
          />
        </div>

        <div className="panel space-y-3 p-4">
          <div className="flex flex-wrap items-end gap-3">
            <label className="text-[12px] text-ink-2">
              <span className="mb-1 block">Body plan genes</span>
              <select className={inputClass} value={primary} onChange={(e) => setPrimary(Number(e.target.value))}>
                {names.map((n, i) => (
                  <option key={n} value={i}>
                    {n}
                  </option>
                ))}
              </select>
            </label>
            <label className="text-[12px] text-ink-2">
              <span className="mb-1 block">Blended with</span>
              <select className={inputClass} value={secondary} onChange={(e) => setSecondary(Number(e.target.value))}>
                {names.map((n, i) => (
                  <option key={n} value={i}>
                    {n}
                  </option>
                ))}
              </select>
            </label>
            <div className="min-w-40 flex-1">
              <Slider label="Share of the second" value={share} min={0} max={1} step={0.05} format={percent} onCommit={setShare} />
            </div>
          </div>
          <div className="flex gap-3">
            <Target target={targets[primary]!} patch={rule.patch} label={names[primary] ?? ''} />
            <Target target={targets[secondary]!} patch={rule.patch} label={names[secondary] ?? ''} />
            <p className="self-center text-[11.5px] text-ink-3">
              The two shapes the network was trained to grow. The genes are its only extra input; change them and the same
              cells rebuild themselves.
            </p>
          </div>
        </div>

        <div className="panel p-4">
          <div className="flex items-center justify-between">
            <h3 className="text-[13px] font-medium">Rule of interaction</h3>
            <Button variant="ghost" onClick={() => setSettings(DEFAULTS)}>
              Reset
            </Button>
          </div>
          <div className="grid gap-x-4 sm:grid-cols-2">
            <Slider
              label="Share of cells updating each step"
              value={settings.fireRate}
              min={0.05}
              max={1}
              step={0.05}
              format={percent}
              changed={settings.fireRate !== DEFAULTS.fireRate}
              onCommit={(fireRate) => setSettings({ ...settings, fireRate })}
            />
            <Slider
              label="Strength of each update"
              value={settings.gain}
              min={0}
              max={1.6}
              step={0.05}
              format={(v) => `×${number(v)}`}
              changed={settings.gain !== DEFAULTS.gain}
              onCommit={(gain) => setSettings({ ...settings, gain })}
            />
            <Slider
              label="Rotation of the neighbourhood"
              value={settings.rotationDeg}
              min={-180}
              max={180}
              step={5}
              format={(v) => `${v}°`}
              changed={settings.rotationDeg !== DEFAULTS.rotationDeg}
              onCommit={(rotationDeg) => setSettings({ ...settings, rotationDeg })}
            />
            <Slider
              label="Noise inside cells"
              value={settings.noise}
              min={0}
              max={0.2}
              step={0.005}
              format={number}
              changed={settings.noise !== DEFAULTS.noise}
              onCommit={(noise) => setSettings({ ...settings, noise })}
            />
          </div>
        </div>
      </div>
    </div>
  )
}

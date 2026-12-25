/** Six organisms growing from single cells, computed here by the simulator's own cell rule. */
import { useEffect, useRef } from 'react'
import type { Cells } from '../../hooks/useCellRule'
import { title } from '../../lib/format'
import { mulberry32, seedState, stepCells, wound, type CellRule } from '../../lib/nca'
import { paintState } from '../../lib/paintCells'
import type { ArchetypeInfo } from '../../types/api'

const SETTINGS = { fireRate: 0.5, gain: 1, rotationDeg: 0, noise: 0 }
const SIZE = 320
const WOUND_EVERY = 420 // frames: every few seconds one of them is hurt
const ADULT_STEPS = 80

interface Body {
  state: Float32Array
  genes: number[]
  random: () => number
}

export function Specimens({ cells, archetypes }: { cells: Cells; archetypes: ArchetypeInfo[] }) {
  const { rule } = cells
  const canvases = useRef<Array<HTMLCanvasElement | null>>([])
  const bodies = useRef<Body[]>([])
  const still = useRef(false)

  const paintOne = useRef<(index: number) => void>(() => {})

  useEffect(() => {
    bodies.current = archetypes.map((_, index) => ({
      state: seedState(rule),
      genes: Array.from({ length: rule.genes }, (__, g) => (g === index ? 1 : 0)),
      random: mulberry32(index + 1),
    }))
    const step = (body: Body) => (body.state = stepCells(rule, body.state, body.genes, SETTINGS, body.random))
    paintOne.current = (index) => {
      const canvas = canvases.current[index]
      const body = bodies.current[index]
      if (canvas && body) paintState(canvas, rule as CellRule, body.state, 'colour')
    }

    still.current = window.matchMedia('(prefers-reduced-motion: reduce)').matches
    let handle = 0
    let frame = 0
    const loop = () => {
      // One body per frame keeps the page light: each advances about ten times a second.
      const index = frame % bodies.current.length
      const body = bodies.current[index]!
      step(body)
      paintOne.current(index)
      frame += 1
      if (frame % WOUND_EVERY === 0) {
        const victim = bodies.current[(frame / WOUND_EVERY) % bodies.current.length]!
        victim.state = wound(rule, victim.state, rule.patch, rule.patch / 2, rule.patch / 2)
      }
      handle = requestAnimationFrame(loop)
    }
    if (still.current) {
      bodies.current.forEach((body, index) => {
        for (let i = 0; i < ADULT_STEPS; i++) step(body)
        paintOne.current(index)
      })
    } else {
      handle = requestAnimationFrame(loop)
    }
    return () => cancelAnimationFrame(handle)
  }, [rule, archetypes])

  const hurt = (index: number) => {
    const body = bodies.current[index]
    if (!body) return
    body.state = wound(rule, body.state, rule.patch, rule.patch / 2, rule.patch / 2)
    if (still.current) {
      for (let i = 0; i < ADULT_STEPS; i++) body.state = stepCells(rule, body.state, body.genes, SETTINGS, body.random)
    }
    paintOne.current(index)
  }

  return (
    <ul className="grid grid-cols-3 gap-px bg-line">
      {archetypes.map((archetype, index) => (
        <li key={archetype.name} className="bg-black">
          <button
            type="button"
            onClick={() => hurt(index)}
            title={archetype.description}
            aria-label={`${title(archetype.name)}: cut off its right half and watch it regrow`}
            className="group relative block w-full cursor-pointer p-2 pb-5"
          >
            <canvas
              ref={(node) => {
                canvases.current[index] = node
              }}
              width={SIZE}
              height={SIZE}
              className="block aspect-square w-full"
            />
            <span className="absolute bottom-1.5 left-2 font-mono text-[10.5px] text-ink-3 group-hover:text-ink">{archetype.name}</span>
          </button>
        </li>
      ))}
    </ul>
  )
}

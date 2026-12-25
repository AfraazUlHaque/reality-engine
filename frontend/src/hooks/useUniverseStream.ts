/**
 * Live state of one universe.  Canvases subscribe to every frame; React panels
 * get a throttled snapshot so they do not re-render at frame rate.  Mount one
 * instance per universe (key the component by id).
 */
import { useCallback, useEffect, useRef, useState } from 'react'
import { useUi } from '../app/store'
import { api } from '../services/api'
import { openStream, type Frame, type StreamConnection, type StreamStatus } from '../services/stream'
import type { FrameHeader, SimEvent } from '../types/api'

export interface Vital {
  step: number
  population: number
  species: number
  mean_energy: number
  mean_resource: number
}

export interface Snapshot {
  status: StreamStatus
  header: FrameHeader | null
  events: SimEvent[]
  vitals: Vital[]
}

const PUBLISH_MS = 180
const EMPTY: Snapshot = { status: 'connecting', header: null, events: [], vitals: [] }

export function useUniverseStream(universeId: string) {
  const [snapshot, setSnapshot] = useState<Snapshot>(EMPTY)
  const listeners = useRef(new Set<(frame: Frame) => void>())
  const latest = useRef<Frame | null>(null)
  const connection = useRef<StreamConnection | null>(null)
  const bodyView = useUi((s) => s.bodyView)

  useEffect(() => {
    let status: StreamStatus = 'connecting'
    let events: SimEvent[] = []
    let vitals: Vital[] = []
    let timer: number | undefined
    let disposed = false

    const publish = () => {
      timer = undefined
      setSnapshot({ status, header: latest.current?.header ?? null, events, vitals })
    }
    const schedule = () => {
      timer ??= window.setTimeout(publish, PUBLISH_MS)
    }

    // Seed the charts with what happened before this page was opened.  Only life
    // universes have a history, so wait for the first frame to say which this is.
    let seeded = false
    const seedHistory = () => {
      seeded = true
      api
        .analytics(universeId, 200)
        .then(({ history }) => {
          if (disposed || !history.step) return
          const past = history.step.map((step, i) => ({
            step,
            population: history.population![i]!,
            species: history.species![i]!,
            mean_energy: history.mean_energy![i]!,
            mean_resource: history.mean_resource![i]!,
          }))
          const first = vitals[0]?.step ?? Infinity
          vitals = [...past.filter((p) => p.step < first), ...vitals]
          schedule()
        })
        .catch(() => {
          // A lost server is already reported by the stream status.
        })
    }

    const onFrame = (frame: Frame) => {
      const step = frame.header.step
      if (latest.current && step < latest.current.header.step) {
        events = []
        vitals = []
      }
      latest.current = frame
      if (!seeded && frame.kind === 'life') seedHistory()
      listeners.current.forEach((listener) => listener(frame))
      if (frame.kind === 'life') {
        if (frame.header.events.length) {
          const known = new Set(events.map((e) => e.seq))
          events = [...events, ...frame.header.events.filter((e) => !known.has(e.seq))].slice(-250)
        }
        if (step > (vitals.at(-1)?.step ?? -1)) {
          const s = frame.header.stats
          vitals = [
            ...vitals,
            {
              step,
              population: s.population!,
              species: s.species!,
              mean_energy: s.mean_energy!,
              mean_resource: s.mean_resource!,
            },
          ]
          if (vitals.length > 600) vitals = vitals.filter((_, i) => i % 2 === 0)
        }
      }
      schedule()
    }

    connection.current = openStream(universeId, useUi.getState().bodyView, onFrame, (next) => {
      status = next
      schedule()
    })

    return () => {
      disposed = true
      window.clearTimeout(timer)
      connection.current?.close()
      connection.current = null
      latest.current = null
    }
  }, [universeId])

  useEffect(() => {
    connection.current?.setView(bodyView)
  }, [bodyView])

  const subscribe = useCallback((listener: (frame: Frame) => void) => {
    listeners.current.add(listener)
    if (latest.current) listener(latest.current)
    return () => {
      listeners.current.delete(listener)
    }
  }, [])

  return { ...snapshot, subscribe }
}

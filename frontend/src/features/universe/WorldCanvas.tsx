/** Camera (zoom, pan), pointer tools and the render loop around WorldRenderer. */
import { useEffect, useImperativeHandle, useRef, useState, type Ref } from 'react'
import type { Frame } from '../../services/stream'
import { number } from '../../lib/format'
import { toWorld, viewScale, WorldRenderer, type Camera } from './renderer'

export interface CanvasHandle {
  zoomBy: (factor: number) => void
  resetView: () => void
  focusOn: (x: number, y: number) => void
  pan: (dx: number, dy: number) => void
}

export interface CanvasProps {
  ref?: Ref<CanvasHandle>
  subscribe: (listener: (frame: Frame) => void) => () => void
  selected: number | null
  brushRadius: number | null
  crosshair: boolean
  label: string
  onAct: (x: number, y: number, organism: number | null) => void
}

const MAX_ZOOM = 10

export function WorldCanvas({ ref, subscribe, selected, brushRadius, crosshair, label, onAct }: CanvasProps) {
  const canvasRef = useRef<HTMLCanvasElement>(null)
  const rendererRef = useRef<WorldRenderer | null>(null)
  const camera = useRef<Camera & { placed: boolean }>({ x: 48, y: 48, zoom: 1, placed: false })
  const pointer = useRef<{ x: number; y: number } | null>(null)
  const drag = useRef<{ x: number; y: number; moved: boolean } | null>(null)
  const hovered = useRef<number | null>(null)
  const options = useRef({ selected, brushRadius })
  const [tip, setTip] = useState<{ x: number; y: number; text: string } | null>(null)
  const [dragging, setDragging] = useState(false)

  useEffect(() => {
    options.current = { selected, brushRadius }
  })

  const renderer = () => (rendererRef.current ??= new WorldRenderer())

  const viewSize = () => {
    const canvas = canvasRef.current!
    return { width: canvas.clientWidth, height: canvas.clientHeight }
  }

  const clamp = () => {
    const c = camera.current
    const { width, height } = renderer().world
    c.zoom = Math.min(MAX_ZOOM, Math.max(1, c.zoom))
    if (c.zoom === 1) {
      c.x = width / 2
      c.y = height / 2
    } else {
      c.x = Math.min(width, Math.max(0, c.x))
      c.y = Math.min(height, Math.max(0, c.y))
    }
  }

  const zoomAt = (factor: number, px?: number, py?: number) => {
    const view = viewSize()
    const x = px ?? view.width / 2
    const y = py ?? view.height / 2
    const c = camera.current
    const before = toWorld(x, y, view, renderer().world, c)
    c.zoom = Math.min(MAX_ZOOM, Math.max(1, c.zoom * factor))
    const after = toWorld(x, y, view, renderer().world, c)
    c.x += before.x - after.x
    c.y += before.y - after.y
    clamp()
  }

  useImperativeHandle(ref, () => ({
    zoomBy: (factor) => zoomAt(factor),
    resetView: () => {
      camera.current.zoom = 1
      clamp()
    },
    focusOn: (x, y) => {
      Object.assign(camera.current, { x, y, zoom: Math.max(camera.current.zoom, 3) })
      clamp()
    },
    pan: (dx, dy) => {
      const c = camera.current
      const step = renderer().world.width / 12 / c.zoom
      c.x += dx * step
      c.y += dy * step
      clamp()
    },
  }))

  useEffect(
    () =>
      subscribe((frame) => {
        renderer().accept(frame, performance.now())
        if (!camera.current.placed) {
          const { width, height } = renderer().world
          Object.assign(camera.current, { x: width / 2, y: height / 2, placed: true })
        }
      }),
    [subscribe],
  )

  useEffect(() => {
    const canvas = canvasRef.current!
    const context = canvas.getContext('2d')!
    let handle = 0
    const render = (now: number) => {
      const ratio = window.devicePixelRatio || 1
      // The element itself, not the ref: a frame can still run while React is removing the canvas.
      const view = { width: canvas.clientWidth, height: canvas.clientHeight }
      const width = Math.round(view.width * ratio)
      const height = Math.round(view.height * ratio)
      if (canvas.width !== width || canvas.height !== height) {
        canvas.width = width
        canvas.height = height
      }
      context.setTransform(ratio, 0, 0, ratio, 0, 0)
      const at = pointer.current
      const radius = options.current.brushRadius
      const brush = at && radius ? { ...toWorld(at.x, at.y, view, renderer().world, camera.current), radius } : null
      renderer().draw(context, view, camera.current, now, {
        selected: options.current.selected,
        hovered: hovered.current,
        brush,
      })
      handle = requestAnimationFrame(render)
    }
    handle = requestAnimationFrame(render)

    // React attaches wheel listeners as passive; zooming must be able to stop the page scrolling.
    const onWheel = (event: WheelEvent) => {
      event.preventDefault()
      const box = canvas.getBoundingClientRect()
      zoomAt(Math.exp(-event.deltaY * 0.0015), event.clientX - box.left, event.clientY - box.top)
    }
    canvas.addEventListener('wheel', onWheel, { passive: false })
    return () => {
      cancelAnimationFrame(handle)
      canvas.removeEventListener('wheel', onWheel)
    }
    // The loop reads everything else through refs.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  const local = (event: React.PointerEvent) => {
    const box = event.currentTarget.getBoundingClientRect()
    return { x: event.clientX - box.left, y: event.clientY - box.top }
  }

  const inspectPoint = (x: number, y: number) => {
    const at = toWorld(x, y, viewSize(), renderer().world, camera.current)
    return { at, id: renderer().pick(at.x, at.y) }
  }

  return (
    <div className="absolute inset-0">
      <canvas
        ref={canvasRef}
        tabIndex={0}
        role="application"
        aria-label={label}
        className="block size-full touch-none outline-none focus-visible:outline-2"
        style={{ cursor: dragging ? 'grabbing' : crosshair ? 'crosshair' : 'default' }}
        onPointerDown={(e) => {
          if (e.button !== 0) return
          e.currentTarget.setPointerCapture(e.pointerId)
          drag.current = { ...local(e), moved: false }
        }}
        onPointerMove={(e) => {
          const here = local(e)
          pointer.current = here
          const start = drag.current
          if (start && (start.moved || Math.hypot(here.x - start.x, here.y - start.y) > 4)) {
            const scale = viewScale(viewSize(), renderer().world, camera.current.zoom)
            camera.current.x -= (here.x - start.x) / scale
            camera.current.y -= (here.y - start.y) / scale
            clamp()
            drag.current = { ...here, moved: true }
            setDragging(true)
            setTip(null)
            return
          }
          const { id } = inspectPoint(here.x, here.y)
          if (id !== hovered.current) {
            hovered.current = id
            const organism = renderer().organisms.find((o) => o.id === id)
            setTip(
              organism
                ? { ...here, text: `#${organism.id} · energy ${number(organism.energy)} · gen ${organism.generation}` }
                : null,
            )
          }
        }}
        onPointerUp={(e) => {
          const start = drag.current
          drag.current = null
          setDragging(false)
          if (!start || start.moved) return
          const { at, id } = inspectPoint(local(e).x, local(e).y)
          const { width, height } = renderer().world
          if (at.x >= 0 && at.y >= 0 && at.x < width && at.y < height) onAct(at.x, at.y, id)
        }}
        onPointerLeave={() => {
          pointer.current = null
          hovered.current = null
          setTip(null)
        }}
      />
      {tip && (
        <div
          className="glass pointer-events-none absolute z-20 rounded-md px-2 py-1 text-[11.5px] whitespace-nowrap num"
          style={{ left: tip.x + 14, top: tip.y + 14 }}
        >
          {tip.text}
        </div>
      )}
    </div>
  )
}

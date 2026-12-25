/** Binary WebSocket frames: uint32 header length, JSON header, raw uint8 arrays. */
import type { BodyView, FrameHeader, LifeHeader, ReactionHeader } from '../types/api'

export interface LifeFrame {
  kind: 'life'
  header: LifeHeader
  resource: Uint8Array
  obstacles: Uint8Array
  biomass: Uint8Array
  bodies: Uint8Array
}

export interface ReactionFrame {
  kind: 'reaction'
  header: ReactionHeader
  field: Uint8Array
}

export type Frame = LifeFrame | ReactionFrame

export function decodeFrame(buffer: ArrayBuffer): Frame {
  const length = new DataView(buffer).getUint32(0, true)
  const header = JSON.parse(
    new TextDecoder().decode(new Uint8Array(buffer, 4, length)),
  ) as FrameHeader
  let offset = 4 + length
  const blobs: Record<string, Uint8Array> = {}
  for (const blob of header.blobs) {
    const size = blob.shape.reduce((a, b) => a * b, 1)
    blobs[blob.name] = new Uint8Array(buffer, offset, size)
    offset += size
  }
  if (header.kind === 'reaction') return { kind: 'reaction', header, field: blobs.field! }
  return {
    kind: 'life',
    header,
    resource: blobs.resource!,
    obstacles: blobs.obstacles!,
    biomass: blobs.biomass!,
    bodies: blobs.bodies!,
  }
}

export type StreamStatus = 'connecting' | 'open' | 'reconnecting' | 'missing'

export interface StreamConnection {
  setView: (view: BodyView) => void
  close: () => void
}

export function openStream(
  universeId: string,
  initialView: BodyView,
  onFrame: (frame: Frame) => void,
  onStatus: (status: StreamStatus) => void,
): StreamConnection {
  let socket: WebSocket | null = null
  let view = initialView
  let closed = false
  let attempts = 0
  let retry: number | undefined

  // A hidden page tells the server, which then stops sending frames and lets the universe idle.
  const send = () => {
    if (socket?.readyState === WebSocket.OPEN) socket.send(JSON.stringify({ view, visible: !document.hidden }))
  }
  document.addEventListener('visibilitychange', send)

  const connect = () => {
    const scheme = window.location.protocol === 'https:' ? 'wss' : 'ws'
    socket = new WebSocket(`${scheme}://${window.location.host}/ws/universes/${universeId}`)
    socket.binaryType = 'arraybuffer'
    socket.onopen = () => {
      attempts = 0
      onStatus('open')
      send()
    }
    socket.onmessage = (event: MessageEvent<ArrayBuffer>) => onFrame(decodeFrame(event.data))
    socket.onclose = (event) => {
      if (closed) return
      if (event.code === 4404) {
        onStatus('missing')
        return
      }
      onStatus('reconnecting')
      retry = window.setTimeout(connect, Math.min(400 * 2 ** attempts++, 5000))
    }
  }

  onStatus('connecting')
  connect()
  return {
    setView: (next) => {
      view = next
      send()
    },
    close: () => {
      closed = true
      window.clearTimeout(retry)
      document.removeEventListener('visibilitychange', send)
      socket?.close()
    },
  }
}

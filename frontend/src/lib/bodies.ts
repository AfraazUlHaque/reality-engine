/** Organism bodies arrive as base64 of premultiplied RGBA cell grids. */

export const BODY_SIZE = 20

export function decodeBytes(base64: string): Uint8Array {
  const raw = atob(base64)
  const out = new Uint8Array(raw.length)
  for (let i = 0; i < raw.length; i++) out[i] = raw.charCodeAt(i)
  return out
}

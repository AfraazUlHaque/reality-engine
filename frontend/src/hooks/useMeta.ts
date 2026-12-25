import { useEffect, useState } from 'react'
import { api, isUnreachable } from '../services/api'
import type { Meta } from '../types/api'

let cached: Promise<Meta> | null = null
const RETRY_MS = 2000

/** Presets, parameter ranges and trait definitions; fetched once per page load. */
export function useMeta() {
  const [meta, setMeta] = useState<Meta | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [attempt, setAttempt] = useState(0)
  useEffect(() => {
    let live = true
    let timer: number | undefined
    cached ??= api.meta()
    cached.then(
      (value) => {
        if (!live) return
        setMeta(value)
        setError(null)
      },
      (e: Error) => {
        cached = null
        if (!live) return
        setError(e.message)
        if (isUnreachable(e)) timer = window.setTimeout(() => setAttempt((n) => n + 1), RETRY_MS)
      },
    )
    return () => {
      live = false
      window.clearTimeout(timer)
    }
  }, [attempt])
  return { meta, error, retry: () => setAttempt((n) => n + 1) }
}

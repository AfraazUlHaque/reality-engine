/** The trained cell rule and target body plans, fetched once and shared. */
import { useEffect, useState } from 'react'
import { decodeBytes, decodeRule, type CellRule } from '../lib/nca'
import { api, errorMessage } from '../services/api'

export interface Cells {
  rule: CellRule
  /** One (patch x patch x 4) premultiplied RGBA image per body plan, as bytes. */
  targets: Uint8Array[]
}

let shared: Promise<Cells> | null = null

function load(): Promise<Cells> {
  shared ??= api.cells().then(
    (payload) => {
      const rule = decodeRule(payload)
      const all = decodeBytes(payload.targets)
      const size = rule.patch * rule.patch * 4
      return { rule, targets: Array.from({ length: all.length / size }, (_, i) => all.slice(i * size, (i + 1) * size)) }
    },
    (error: unknown) => {
      shared = null // so that a retry asks again
      throw error
    },
  )
  return shared
}

export function useCellRule() {
  const [cells, setCells] = useState<Cells | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    let live = true
    load().then(
      (value) => {
        if (live) setCells(value)
      },
      (e) => {
        if (live) setError(errorMessage(e))
      },
    )
    return () => {
      live = false
    }
  }, [attempt])

  const retry = () => {
    setError(null)
    setAttempt((n) => n + 1)
  }
  return { cells, error, retry }
}

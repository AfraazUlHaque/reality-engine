/** What the scientist can study; fetched once per screen, with a manual retry. */
import { useCallback, useEffect, useState } from 'react'
import { api, errorMessage } from '../services/api'
import type { ScientistCatalog } from '../types/research'

export function useCatalog() {
  const [catalog, setCatalog] = useState<ScientistCatalog | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    let live = true
    api.catalog().then(
      (value) => {
        if (!live) return
        setCatalog(value)
        setError(null)
      },
      (e) => live && setError(errorMessage(e)),
    )
    return () => {
      live = false
    }
  }, [attempt])

  const retry = useCallback(() => setAttempt((n) => n + 1), [])
  return { catalog, error, retry }
}

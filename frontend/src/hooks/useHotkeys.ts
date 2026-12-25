import { useEffect, useRef } from 'react'

/** Single-key shortcuts that stay out of the way while the user is typing. */
export function useHotkeys(bindings: Record<string, () => void>) {
  const current = useRef(bindings)
  useEffect(() => {
    current.current = bindings
  })
  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if (event.ctrlKey || event.metaKey || event.altKey) return
      const target = event.target as HTMLElement | null
      if (target?.closest('input, select, textarea, [contenteditable="true"], dialog')) return
      // Space and Enter on a focused button already click it.
      if ((event.key === ' ' || event.key === 'Enter') && target?.closest('button, a')) return
      const action = current.current[event.key.length === 1 ? event.key.toLowerCase() : event.key]
      if (action) {
        event.preventDefault()
        action()
      }
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [])
}

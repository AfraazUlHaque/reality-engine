import katex from 'katex'
import 'katex/dist/katex.min.css'
import { useMemo } from 'react'

/** A discovered or true law.  The plain-text form is kept for screen readers and copying. */
export function Equation({ latex, text, display = false }: { latex: string; text?: string; display?: boolean }) {
  const html = useMemo(
    () => katex.renderToString(latex, { throwOnError: false, displayMode: display, output: 'htmlAndMathml', strict: false }),
    [latex, display],
  )
  return (
    <span
      className={display ? 'block overflow-x-auto py-1' : 'inline-block max-w-full overflow-x-auto align-middle'}
      title={text}
      dangerouslySetInnerHTML={{ __html: html }}
    />
  )
}

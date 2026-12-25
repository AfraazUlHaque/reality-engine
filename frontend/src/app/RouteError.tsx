/** What a visitor sees when a screen cannot load or crashes, in place of the router's developer page. */
import { useRouteError } from 'react-router-dom'
import { Button } from '../components/ui'

export function RouteError() {
  const error = useRouteError()
  return (
    <div role="alert" className="grid h-full place-items-center p-6">
      <div className="max-w-md text-center">
        <h1 className="font-display text-xl">This screen did not load</h1>
        <p className="mt-2 text-[13px] text-ink-2">
          The app may have been rebuilt while this tab was open, or the server may have stopped. Reloading usually fixes
          it.
        </p>
        <p className="mt-2 text-[11.5px] break-words text-ink-3">{error instanceof Error ? error.message : String(error)}</p>
        <Button variant="primary" className="mt-3" onClick={() => window.location.reload()}>
          Reload
        </Button>
      </div>
    </div>
  )
}

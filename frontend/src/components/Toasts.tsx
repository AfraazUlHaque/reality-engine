import { useUi } from '../app/store'
import { Icon } from './Icon'

export function Toasts() {
  const toasts = useUi((s) => s.toasts)
  const dismiss = useUi((s) => s.dismiss)
  return (
    <div aria-live="polite" className="pointer-events-none fixed right-4 bottom-4 z-50 flex flex-col items-end gap-2">
      {toasts.map((toast) => (
        <div
          key={toast.id}
          className={`glass pointer-events-auto flex max-w-sm items-center gap-3 rounded-lg px-3 py-2 text-[13px] ${
            toast.tone === 'error' ? 'border-rose/50!' : ''
          }`}
        >
          <span className={toast.tone === 'error' ? 'text-rose' : 'text-accent'}>
            <Icon name={toast.tone === 'error' ? 'close' : 'check'} size={15} />
          </span>
          <span>{toast.message}</span>
          <button type="button" aria-label="Dismiss" className="cursor-pointer text-ink-3" onClick={() => dismiss(toast.id)}>
            <Icon name="close" size={13} />
          </button>
        </div>
      ))}
    </div>
  )
}

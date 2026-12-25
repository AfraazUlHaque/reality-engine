import { useEffect, useRef, useState } from 'react'
import { Button, ErrorNote } from '../../components/ui'
import { title } from '../../lib/format'
import { api, errorMessage } from '../../services/api'
import type { Meta, UniverseDetail } from '../../types/api'
import { inputClass } from '../../components/form'

interface Props {
  meta: Meta
  onClose: () => void
  onCreated: (universe: UniverseDetail) => void
}

const REACTION = 'reaction'

export function NewUniverseDialog({ meta, onClose, onCreated }: Props) {
  const ref = useRef<HTMLDialogElement>(null)
  const [choice, setChoice] = useState('genesis')
  const [pattern, setPattern] = useState('coral')
  const [name, setName] = useState('')
  const [seed, setSeed] = useState(() => Math.floor(Math.random() * 10_000))
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    const dialog = ref.current
    if (dialog && !dialog.open) dialog.showModal()
  }, [])

  const create = async () => {
    setBusy(true)
    setError(null)
    try {
      const body =
        choice === REACTION
          ? { kind: 'reaction', pattern, seed, name, size: 128 }
          : { kind: 'life', preset: choice, name, overrides: { seed } }
      onCreated(await api.createUniverse(body))
    } catch (e) {
      setError(errorMessage(e))
      setBusy(false)
    }
  }

  const options = [
    ...Object.entries(meta.presets).map(([id, p]) => ({ id, label: p.label, description: p.description })),
    { id: REACTION, label: 'Reaction chamber', description: 'Gray-Scott chemistry: two reagents that organise into spots, coral or mazes.' },
  ]

  return (
    <dialog
      ref={ref}
      onClose={onClose}
      aria-labelledby="new-universe-title"
      className="panel m-auto w-[min(640px,92vw)] p-0 text-ink backdrop:bg-black/70"
    >
      <form
        method="dialog"
        onSubmit={(e) => {
          e.preventDefault()
          void create()
        }}
        className="p-6"
      >
        <h2 id="new-universe-title" className="font-display text-[17px] leading-tight">
          New universe
        </h2>
        <p className="mt-1 mb-5 text-[13px] text-ink-2">Each starting condition is a real parameter set. The same seed replays the same history.</p>

        <div role="radiogroup" aria-label="Starting conditions" className="grid grid-cols-2 gap-2">
          {options.map((o) => (
            <label
              key={o.id}
              className={`cursor-pointer rounded-md border p-3 ${
                choice === o.id
                  ? 'border-accent bg-accent/10'
                  : 'border-line bg-white/[0.02] hover:border-line-strong hover:bg-white/[0.05]'
              }`}
            >
              <input type="radio" name="preset" value={o.id} checked={choice === o.id} onChange={() => setChoice(o.id)} className="sr-only" />
              <span className="block text-[13.5px] font-medium">{o.label}</span>
              <span className="mt-0.5 block text-[11.5px] leading-snug text-ink-2">{o.description}</span>
            </label>
          ))}
        </div>

        <div className="mt-4 flex flex-wrap items-end gap-3 text-[12px]">
          {choice === REACTION && (
            <label className="flex flex-col gap-1 text-ink-2">
              Pattern
              <select value={pattern} onChange={(e) => setPattern(e.target.value)} className={inputClass}>
                {Object.keys(meta.patterns).map((p) => (
                  <option key={p} value={p}>
                    {title(p)}
                  </option>
                ))}
              </select>
            </label>
          )}
          <label className="flex min-w-40 flex-1 flex-col gap-1 text-ink-2">
            Name (optional)
            <input value={name} maxLength={60} onChange={(e) => setName(e.target.value)} className={inputClass} />
          </label>
          <label className="flex w-28 flex-col gap-1 text-ink-2">
            Random seed
            <input
              type="number"
              min={0}
              value={seed}
              onChange={(e) => setSeed(Math.max(0, Math.floor(Number(e.target.value) || 0)))}
              className={`${inputClass} font-mono`}
            />
          </label>
        </div>

        {error && (
          <div className="mt-3">
            <ErrorNote message={error} />
          </div>
        )}
        <div className="mt-5 flex justify-end gap-2">
          <Button variant="ghost" onClick={() => ref.current?.close()}>
            Cancel
          </Button>
          <Button variant="primary" type="submit" disabled={busy}>
            {busy ? 'Creating…' : 'Create universe'}
          </Button>
        </div>
      </form>
    </dialog>
  )
}

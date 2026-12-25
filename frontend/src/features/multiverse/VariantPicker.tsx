import { VARIANT_CHOICES } from './variants'

export function VariantPicker({ chosen, onChange, max }: { chosen: string[]; onChange: (labels: string[]) => void; max: number }) {
  return (
    <fieldset>
      <legend className="mb-1 text-[12px] text-ink-2">Universes to compare (up to {max})</legend>
      <div className="flex flex-wrap gap-1.5">
        {VARIANT_CHOICES.map((v) => {
          const on = chosen.includes(v.label)
          return (
            <label
              key={v.label}
              title={v.hint}
              className={`cursor-pointer rounded-md border px-2 py-1 text-[12px] has-focus-visible:outline-2 has-focus-visible:outline-accent ${
                on ? 'border-accent/50 bg-accent/10 text-accent' : 'border-line text-ink-3 hover:text-ink'
              } ${!on && chosen.length >= max ? 'opacity-40' : ''}`}
            >
              <input
                type="checkbox"
                className="sr-only"
                checked={on}
                disabled={!on && chosen.length >= max}
                onChange={() => onChange(on ? chosen.filter((l) => l !== v.label) : [...chosen, v.label])}
              />
              {v.label}
            </label>
          )
        })}
      </div>
    </fieldset>
  )
}

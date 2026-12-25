/** Labelled form controls used by the research screens. */
import type { ReactNode } from 'react'

export function Field({ label, hint, children }: { label: string; hint?: string; children: ReactNode }) {
  return (
    <label className="block text-[12px]" title={hint}>
      <span className="mb-1.5 block font-medium text-ink-2">{label}</span>
      {children}
    </label>
  )
}

export const inputClass = 'w-full rounded-md border border-line bg-bg px-2.5 py-1.5 text-[13px] text-ink'

export function NumberField({
  label,
  value,
  onChange,
  min,
  max,
  step = 1,
  hint,
}: {
  label: string
  value: number
  onChange: (v: number) => void
  min: number
  max: number
  step?: number
  hint?: string
}) {
  return (
    <Field label={label} hint={hint}>
      <input
        type="number"
        className={`${inputClass} font-mono`}
        value={value}
        min={min}
        max={max}
        step={step}
        onChange={(e) => onChange(Number(e.target.value))}
        onBlur={() => onChange(Math.min(max, Math.max(min, value)))}
      />
    </Field>
  )
}

export function Checkbox({ label, checked, onChange, hint }: { label: string; checked: boolean; onChange: (v: boolean) => void; hint?: string }) {
  return (
    <label className="flex cursor-pointer items-center gap-2 text-[12px] text-ink-2" title={hint}>
      <input type="checkbox" checked={checked} onChange={(e) => onChange(e.target.checked)} className="size-3.5 accent-accent" />
      {label}
    </label>
  )
}

/** A short list of mutually exclusive choices shown as one control. */
export function Segmented<T extends string>({
  label,
  options,
  value,
  onChange,
}: {
  label: string
  options: ReadonlyArray<{ id: T; label: string; hint?: string }>
  value: T
  onChange: (v: T) => void
}) {
  return (
    <fieldset className="text-[12px]">
      <legend className="mb-1.5 font-medium text-ink-2">{label}</legend>
      <div className="flex gap-px rounded-md border border-line bg-bg p-0.5">
        {options.map((o) => (
          <label
            key={o.id}
            title={o.hint}
            className={`flex-1 cursor-pointer rounded-lg px-2 py-1.5 text-center font-medium transition has-focus-visible:outline-2 has-focus-visible:outline-accent ${
              o.id === value ? 'bg-line-strong text-ink' : 'text-ink-3 hover:text-ink'
            }`}
          >
            <input type="radio" className="sr-only" name={label} checked={o.id === value} onChange={() => onChange(o.id)} />
            {o.label}
          </label>
        ))}
      </div>
    </fieldset>
  )
}

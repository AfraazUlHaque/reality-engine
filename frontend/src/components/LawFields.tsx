/** Overrides for the coefficients of the simulated world, which the learner must then discover. */
import { number, title } from '../lib/format'
import type { ScientistCatalog } from '../types/research'
import { NumberField } from './form'

export function LawFields({
  laws,
  values,
  onChange,
}: {
  laws: ScientistCatalog['laws']
  values: Record<string, number>
  onChange: (values: Record<string, number>) => void
}) {
  return (
    <details className="text-[12px]">
      <summary className="cursor-pointer text-ink-2">Change the hidden coefficients</summary>
      <div className="mt-2 grid grid-cols-2 gap-2">
        {laws.map((law) => (
          <NumberField
            key={law.name}
            label={title(law.name)}
            value={values[law.name] ?? law.default}
            min={law.min}
            max={law.max}
            step={(law.max - law.min) / 200}
            hint={`Default ${number(law.default)}`}
            onChange={(v) => onChange({ ...values, [law.name]: v })}
          />
        ))}
      </div>
    </details>
  )
}

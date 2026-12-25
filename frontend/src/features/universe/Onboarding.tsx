import { useState } from 'react'
import { Button, Kbd } from '../../components/ui'

const STEPS = [
  {
    heading: 'This universe is being computed right now',
    body: 'Every organism is a patch of cells run by a small neural network that looks only at its neighbours. Their genes, energy and positions decide what happens next.',
  },
  {
    heading: 'Click an organism',
    body: 'The inspector shows its cells, energy, genome, senses and family line. Zoom with the mouse wheel and drag to move around.',
  },
  {
    heading: 'Then interfere',
    body: 'Wound an organism and watch it regrow, seed a new body plan, raise rock, or strike with a meteor. Every change is logged so the run can be reproduced.',
  },
]

export function Onboarding({ onDone }: { onDone: () => void }) {
  const [step, setStep] = useState(0)
  const last = step === STEPS.length - 1
  return (
    <div role="dialog" aria-label="Introduction" className="glass w-[320px] rounded-lg p-4">
      <div className="eyebrow">
        Welcome · {step + 1} of {STEPS.length}
      </div>
      <h2 className="mt-2 font-display text-[14px] leading-snug">{STEPS[step]!.heading}</h2>
      <p className="mt-1.5 text-[13px] leading-relaxed text-ink-2">{STEPS[step]!.body}</p>
      {step === 1 && (
        <p className="mt-2 text-[11.5px] text-ink-3">
          <Kbd>Space</Kbd> play or pause · <Kbd>.</Kbd> step · <Kbd>H</Kbd> hidden state · <Kbd>3</Kbd> 3D view ·{' '}
          <Kbd>0</Kbd> fit view
        </p>
      )}
      <div className="mt-4 flex justify-between">
        <Button variant="ghost" onClick={onDone}>
          Skip
        </Button>
        <Button variant="primary" onClick={() => (last ? onDone() : setStep(step + 1))}>
          {last ? 'Start exploring' : 'Next'}
        </Button>
      </div>
    </div>
  )
}

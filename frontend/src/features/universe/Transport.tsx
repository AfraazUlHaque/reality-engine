import { IconButton } from '../../components/ui'
import { integer, number } from '../../lib/format'

const SPEEDS = [5, 10, 20, 40, 80, 160]

interface Props {
  playing: boolean
  speed: number
  rate: number
  step: number
  disabled?: boolean
  onToggle: () => void
  onStep: () => void
  onReset: () => void
  onSpeed: (speed: number) => void
}

export function Transport({ playing, speed, rate, step, disabled, onToggle, onStep, onReset, onSpeed }: Props) {
  return (
    <div className="glass flex items-center gap-1.5 rounded-lg px-1.5 py-1">
      <IconButton label={playing ? 'Pause' : 'Play'} shortcut="Space" icon={playing ? 'pause' : 'play'} onClick={onToggle} disabled={disabled} className="bg-ink !text-bg hover:bg-white" />
      <IconButton label="Step one tick" shortcut="." icon="step" onClick={onStep} disabled={disabled || playing} />
      <IconButton label="Reset to the start" icon="reset" onClick={onReset} disabled={disabled} />
      <label className="ml-1 flex items-center gap-1.5 text-[11.5px] text-ink-3">
        <span className="max-xl:sr-only">Speed</span>
        <select
          aria-label="Ticks per second"
          value={speed}
          disabled={disabled}
          onChange={(e) => onSpeed(Number(e.target.value))}
          className="h-[30px] cursor-pointer rounded-lg border border-line bg-raised px-2 text-[12px] font-medium text-ink"
        >
          {[...new Set([...SPEEDS, speed])]
            .sort((a, b) => a - b)
            .map((v) => (
              <option key={v} value={v}>
                {v} ticks/s
              </option>
            ))}
        </select>
      </label>
      <div className="ml-1 min-w-22 border-l border-line pl-2 text-[11px] leading-tight whitespace-nowrap text-ink-3">
        <div className="font-mono text-[13px] text-ink num">tick {integer(step)}</div>
        <div className="num">{playing ? `${number(rate, 2)} per second` : 'paused'}</div>
      </div>
    </div>
  )
}

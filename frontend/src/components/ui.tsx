/** Small building blocks used across the screens. */
import { useEffect, useId, useState, type ButtonHTMLAttributes, type ReactNode } from 'react'
import { Icon, type IconName } from './Icon'

const cx = (...parts: Array<string | false | null | undefined>) => parts.filter(Boolean).join(' ')

type Variant = 'default' | 'primary' | 'ghost' | 'danger'

const VARIANTS: Record<Variant, string> = {
  default:
    'border border-line-strong bg-raised text-ink hover:bg-line',
  primary:
    'bg-ink font-semibold text-bg hover:bg-white',
  ghost: 'text-ink-2 hover:bg-white/[0.06] hover:text-ink',
  danger: 'border border-rose/40 bg-rose/[0.06] text-rose hover:bg-rose/15',
}

export function Button({
  variant = 'default',
  icon,
  className,
  children,
  type = 'button',
  ...props
}: ButtonHTMLAttributes<HTMLButtonElement> & { variant?: Variant; icon?: IconName }) {
  return (
    <button
      type={type}
      className={cx(
        'inline-flex h-8 cursor-pointer items-center justify-center gap-2 rounded-md px-3 text-[13px] font-medium whitespace-nowrap transition-colors',
        'disabled:cursor-not-allowed disabled:opacity-40',
        VARIANTS[variant],
        className,
      )}
      {...props}
    >
      {icon && <Icon name={icon} size={15} />}
      {children}
    </button>
  )
}

export function Tooltip({
  text,
  shortcut,
  side = 'top',
  children,
}: {
  text: string
  shortcut?: string
  side?: 'top' | 'right' | 'bottom' | 'left'
  children: ReactNode
}) {
  const place = {
    top: 'bottom-full left-1/2 -translate-x-1/2 mb-2',
    bottom: 'top-full left-1/2 -translate-x-1/2 mt-2',
    right: 'left-full top-1/2 -translate-y-1/2 ml-2',
    left: 'right-full top-1/2 -translate-y-1/2 mr-2',
  }[side]
  return (
    <span className="group/tip relative inline-flex">
      {children}
      <span
        role="presentation"
        className={cx(
          'glass pointer-events-none absolute z-40 rounded-lg px-2.5 py-1.5 text-[12px] font-medium whitespace-nowrap text-ink',
          'opacity-0 transition-opacity delay-150 group-focus-within/tip:opacity-100 group-hover/tip:opacity-100',
          place,
        )}
      >
        {text}
        {shortcut && <Kbd className="ml-1.5">{shortcut}</Kbd>}
      </span>
    </span>
  )
}

export function IconButton({
  label,
  icon,
  active,
  shortcut,
  side,
  className,
  ...props
}: ButtonHTMLAttributes<HTMLButtonElement> & {
  label: string
  icon: IconName
  active?: boolean
  shortcut?: string
  side?: 'top' | 'right' | 'bottom' | 'left'
}) {
  return (
    <Tooltip text={label} shortcut={shortcut} side={side}>
      <button
        type="button"
        aria-label={label}
        aria-pressed={active}
        className={cx(
          'grid size-8 cursor-pointer place-items-center rounded-md transition-colors',
          'disabled:cursor-not-allowed disabled:opacity-40',
          active
            ? 'bg-line-strong text-ink'
            : 'text-ink-2 hover:bg-line hover:text-ink',
          className,
        )}
        {...props}
      >
        <Icon name={icon} size={17} />
      </button>
    </Tooltip>
  )
}

/** A destructive button that asks for a second click instead of opening a dialog. */
export function ConfirmButton({ label, confirm, onConfirm }: { label: string; confirm: string; onConfirm: () => void }) {
  const [armed, setArmed] = useState(false)
  useEffect(() => {
    if (!armed) return
    const timer = window.setTimeout(() => setArmed(false), 3000)
    return () => window.clearTimeout(timer)
  }, [armed])
  return (
    <Button
      variant={armed ? 'danger' : 'ghost'}
      icon="trash"
      onClick={() => {
        setArmed(!armed)
        if (armed) onConfirm()
      }}
    >
      {armed ? confirm : label}
    </Button>
  )
}

export function Kbd({ children, className }: { children: ReactNode; className?: string }) {
  return (
    <kbd
      className={cx('rounded-[5px] border border-line-strong bg-white/[0.05] px-1.5 py-px font-mono text-[10px] text-ink-2', className)}
    >
      {children}
    </kbd>
  )
}

export function Badge({ children, tone = 'neutral' }: { children: ReactNode; tone?: 'neutral' | 'good' | 'warn' | 'bad' | 'accent' }) {
  const tones = {
    neutral: 'border-line-strong bg-white/[0.04] text-ink-2',
    good: 'border-good/35 bg-good/10 text-good',
    warn: 'border-amber/35 bg-amber/10 text-amber',
    bad: 'border-rose/35 bg-rose/10 text-rose',
    accent: 'border-accent/35 bg-accent/10 text-accent',
  }
  return (
    <span className={cx('inline-flex items-center gap-1 rounded-sm border px-1.5 py-px text-[11.5px] font-medium', tones[tone])}>
      {children}
    </span>
  )
}

export function Tabs<T extends string>({
  tabs,
  value,
  onChange,
  label,
}: {
  tabs: ReadonlyArray<{ id: T; label: string; badge?: number }>
  value: T
  onChange: (id: T) => void
  label: string
}) {
  return (
    <div role="tablist" aria-label={label} className="flex gap-4 overflow-x-auto border-b border-line px-3">
      {tabs.map((tab, i) => (
        <button
          key={tab.id}
          role="tab"
          type="button"
          aria-selected={tab.id === value}
          tabIndex={tab.id === value ? 0 : -1}
          onClick={() => onChange(tab.id)}
          onKeyDown={(e) => {
            const move = e.key === 'ArrowRight' ? 1 : e.key === 'ArrowLeft' ? -1 : 0
            if (!move) return
            e.preventDefault()
            e.stopPropagation()
            const next = tabs[(i + move + tabs.length) % tabs.length]!
            onChange(next.id)
            const buttons = e.currentTarget.parentElement?.querySelectorAll('button')
            buttons?.[(i + move + tabs.length) % tabs.length]?.focus()
          }}
          className={cx(
            'relative cursor-pointer px-0.5 py-2.5 text-[14px] font-medium whitespace-nowrap',
            tab.id === value
              ? 'text-ink after:absolute after:inset-x-0 after:bottom-0 after:h-0.5 after:bg-ink'
              : 'text-ink-3 hover:text-ink',
          )}
        >
          {tab.label}
          {!!tab.badge && <span className="ml-1.5 font-mono text-[10px] text-ink-2 num">{tab.badge}</span>}
        </button>
      ))}
    </div>
  )
}

export function Stat({ label, value, hint }: { label: string; value: ReactNode; hint?: string }) {
  return (
    <div title={hint}>
      <div className="eyebrow">{label}</div>
      <div className="mt-0.5 font-mono text-[15px] leading-tight text-ink">{value}</div>
    </div>
  )
}

export function Meter({
  label,
  value,
  max,
  marker,
  text,
  tone = 'accent',
}: {
  label: string
  value: number
  max: number
  marker?: number
  text: string
  tone?: 'accent' | 'violet' | 'amber'
}) {
  const fill = { accent: 'bg-accent', violet: 'bg-violet', amber: 'bg-amber' }[tone]
  const track = { accent: 'bg-accent/15', violet: 'bg-violet/15', amber: 'bg-amber/15' }[tone]
  const share = (v: number) => `${Math.min(100, Math.max(0, (v / Math.max(max, 1e-9)) * 100))}%`
  return (
    <div>
      <div className="flex justify-between text-[11.5px]">
        <span className="text-ink-2">{label}</span>
        <span className="text-ink num">{text}</span>
      </div>
      <div
        role="meter"
        aria-label={label}
        aria-valuemin={0}
        aria-valuemax={Math.round(max)}
        aria-valuenow={Math.round(value)}
        aria-valuetext={text}
        className={cx('relative mt-1.5 h-1 overflow-hidden', track)}
      >
        <div className={cx('h-full transition-[width] duration-300', fill)} style={{ width: share(value) }} />
        {marker !== undefined && <div className="absolute inset-y-0 w-0.5 bg-ink/80" style={{ left: share(marker) }} />}
      </div>
    </div>
  )
}

export function Slider({
  label,
  value,
  min,
  max,
  step,
  format = String,
  help,
  changed,
  disabled,
  onCommit,
}: {
  label: string
  value: number
  min: number
  max: number
  step: number
  format?: (v: number) => string
  help?: string
  changed?: boolean
  disabled?: boolean
  onCommit: (v: number) => void
}) {
  const id = useId()
  // While dragging we show the draft; otherwise the value reported by the server.
  const [draft, setDraft] = useState<number | null>(null)
  const shown = draft ?? value
  const commit = () => {
    if (draft !== null && draft !== value) onCommit(draft)
    setDraft(null)
  }
  return (
    <div className="py-1">
      <div className="flex items-baseline justify-between gap-2 text-[12px]">
        <label htmlFor={id} className="text-ink-2" title={help}>
          {label}
          {changed && <span className="ml-1.5 text-amber" title="Changed from the default">●</span>}
        </label>
        <span className="font-mono text-[11.5px] text-ink num">{format(shown)}</span>
      </div>
      <input
        id={id}
        type="range"
        className="w-full"
        min={min}
        max={max}
        step={step}
        value={shown}
        disabled={disabled}
        aria-valuetext={format(shown)}
        style={{ '--fill': `${((shown - min) / (max - min || 1)) * 100}%` } as React.CSSProperties}
        onChange={(e) => setDraft(Number(e.target.value))}
        onPointerUp={commit}
        onKeyUp={commit}
        onBlur={commit}
      />
    </div>
  )
}

export function EmptyState({ title, children, action }: { title: string; children?: ReactNode; action?: ReactNode }) {
  return (
    <div className="flex h-full flex-col items-center justify-center gap-3 p-8 text-center">
      <div className="font-display text-[16px] text-ink">{title}</div>
      {children && <div className="max-w-md text-[13.5px] leading-relaxed text-ink-2">{children}</div>}
      {action && <div className="mt-2">{action}</div>}
    </div>
  )
}

export function ErrorNote({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div role="alert" className="flex items-center gap-3 rounded-lg border border-rose/40 bg-rose/10 px-3 py-2 text-[13px]">
      <span className="text-ink">{message}</span>
      {onRetry && (
        <Button variant="ghost" onClick={onRetry}>
          Try again
        </Button>
      )}
    </div>
  )
}

export function Spinner({ label }: { label: string }) {
  return (
    <div role="status" className="flex h-full flex-col items-center justify-center gap-3 p-6">
      <div className="size-7 animate-spin rounded-full border-2 border-accent/25 border-t-accent" />
      <div className="text-[13px] text-ink-2">{label}</div>
    </div>
  )
}

/** The title bar every screen starts with. */
export function PageHeader({ title, subtitle, children }: { title: string; subtitle?: string; children?: ReactNode }) {
  return (
    <header className="flex min-h-[68px] flex-wrap items-center gap-x-4 gap-y-2 border-b border-line bg-surface px-5 py-2.5">
      <div className="min-w-0">
        <h1 className="font-display text-[19px] leading-tight">{title}</h1>
        {subtitle && <p className="text-[13px] text-ink-3">{subtitle}</p>}
      </div>
      {children}
    </header>
  )
}

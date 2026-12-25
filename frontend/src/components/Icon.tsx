import type { ReactNode } from 'react'

const PATHS = {
  play: <path d="M7 4.5v15l12-7.5z" fill="currentColor" stroke="none" />,
  pause: (
    <>
      <rect x="6.5" y="5" width="3.8" height="14" rx="1" fill="currentColor" stroke="none" />
      <rect x="13.7" y="5" width="3.8" height="14" rx="1" fill="currentColor" stroke="none" />
    </>
  ),
  step: (
    <>
      <path d="M6 5v14l9-7z" />
      <path d="M18 5v14" />
    </>
  ),
  reset: (
    <>
      <path d="M3.5 12a8.5 8.5 0 1 0 2.6-6.1" />
      <path d="M4 3.5V9h5.5" />
    </>
  ),
  cursor: <path d="M5 3.5 19 11l-6.2 1.8L10 19z" />,
  meteor: (
    <>
      <circle cx="9" cy="15" r="5" />
      <path d="M12.5 11.5 20 4M10 7l3-3M17 14l3-3" />
    </>
  ),
  bloom: (
    <>
      <path d="M12 21c-4 0-6.5-2.6-6.5-6 0-4 6.5-11.5 6.5-11.5s6.5 7.500 6.500 11.5c0 3.4-2.5 6-6.5 6Z" />
      <path d="M9.5 15a2.8 2.8 0 0 0 2.5 2.6" />
    </>
  ),
  wound: (
    <>
      <circle cx="6" cy="7" r="2.8" />
      <circle cx="6" cy="17" r="2.8" />
      <path d="M8.4 8.6 20 18M8.4 15.4 20 6" />
    </>
  ),
  seed: (
    <>
      <circle cx="12" cy="12" r="8.5" strokeDasharray="3 3" />
      <path d="M12 8v8M8 12h8" />
    </>
  ),
  rock: <path d="m4 18 3-9 5-4 6 4 2 9z" />,
  erase: (
    <>
      <path d="m4.5 15.5 9-9a2 2 0 0 1 2.8 0l3.2 3.2a2 2 0 0 1 0 2.8L12 20H9z" />
      <path d="M9 11l6 6M9 20h11" />
    </>
  ),
  drought: (
    <>
      <circle cx="12" cy="12" r="4" />
      <path d="M12 2.5v3M12 18.5v3M2.5 12h3M18.5 12h3M5.3 5.3l2.1 2.1M16.6 16.6l2.1 2.1M18.7 5.3l-2.1 2.1M7.4 16.6l-2.1 2.1" />
    </>
  ),
  heat: <path d="M10 14.8V5a2 2 0 1 1 4 0v9.8a4 4 0 1 1-4 0ZM12 9v8" />,
  plague: (
    <>
      <path d="M12 3a8 8 0 0 0-5 14.2V20h10v-2.8A8 8 0 0 0 12 3Z" />
      <circle cx="9" cy="11.5" r="1.6" fill="currentColor" stroke="none" />
      <circle cx="15" cy="11.5" r="1.6" fill="currentColor" stroke="none" />
      <path d="M10.5 20v-2.5M13.5 20v-2.5" />
    </>
  ),
  cube: (
    <>
      <path d="m12 3 8 4.5v9L12 21l-8-4.5v-9z" />
      <path d="m4 7.5 8 4.5 8-4.5M12 12v9" />
    </>
  ),
  eye: (
    <>
      <path d="M2.5 12S6 5.5 12 5.5 21.5 12 21.5 12 18 18.5 12 18.5 2.5 12 2.5 12Z" />
      <circle cx="12" cy="12" r="3" />
    </>
  ),
  plus: <path d="M12 5v14M5 12h14" />,
  minus: <path d="M5 12h14" />,
  target: (
    <>
      <circle cx="12" cy="12" r="7" />
      <circle cx="12" cy="12" r="1.5" fill="currentColor" />
      <path d="M12 2v3M12 19v3M2 12h3M19 12h3" />
    </>
  ),
  trash: <path d="M4 7h16M10 11v6M14 11v6M6 7l1 13h10l1-13M9 7V4h6v3" />,
  close: <path d="m6 6 12 12M18 6 6 18" />,
  help: (
    <>
      <circle cx="12" cy="12" r="9" />
      <path d="M9.5 9.3a2.6 2.6 0 0 1 5 .9c0 1.8-2.5 2.2-2.5 3.8M12 17.2h.01" />
    </>
  ),
  universe: (
    <>
      <circle cx="12" cy="12" r="3" />
      <ellipse cx="12" cy="12" rx="10" ry="4.2" transform="rotate(-24 12 12)" />
    </>
  ),
  lab: <path d="M9 3h6M10 3v6L4.8 18a2 2 0 0 0 1.7 3h11a2 2 0 0 0 1.7-3L14 9V3M7.5 15h9" />,
  scientist: (
    <>
      <circle cx="10.5" cy="10.5" r="6.5" />
      <path d="m15.5 15.5 5 5M8 11l1.8 1.8L13.5 9" />
    </>
  ),
  multiverse: (
    <>
      <circle cx="6" cy="6" r="3" />
      <circle cx="18" cy="6" r="3" />
      <circle cx="12" cy="18" r="3" />
      <path d="M8 8.2 10.8 15M16 8.2 13.2 15M9 6h6" />
    </>
  ),
  observatory: <path d="M4 20V4M4 20h16M8 16l3.5-5 3 3L20 7" />,
  experiments: (
    <>
      <path d="M4 7h10M18 7h2M4 17h2M10 17h10" />
      <circle cx="16" cy="7" r="2.3" />
      <circle cx="8" cy="17" r="2.3" />
    </>
  ),
  download: <path d="M12 4v11m0 0 4-4m-4 4-4-4M5 20h14" />,
  table: <path d="M4 5h16v14H4zM4 10h16M10 10v9" />,
  chevron: <path d="m9 6 6 6-6 6" />,
  check: <path d="m5 12.5 4.5 4.5L19 7.5" />,
} satisfies Record<string, ReactNode>

export type IconName = keyof typeof PATHS

export function Icon({ name, size = 18, className }: { name: IconName; size?: number; className?: string }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth={1.7}
      strokeLinecap="round"
      strokeLinejoin="round"
      className={className}
      aria-hidden="true"
    >
      {PATHS[name]}
    </svg>
  )
}

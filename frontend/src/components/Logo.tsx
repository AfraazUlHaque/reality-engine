/** A cell (hexagon), its nucleus, and one observer in orbit. */
export function Logo({ size = 32 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 32 32" role="img" aria-label="Reality Engine" fill="currentColor">
      <path
        d="M16 4.5 25.96 10.25V21.75L16 27.5 6.04 21.75V10.25Z"
        fill="none"
        stroke="currentColor"
        strokeWidth="2"
        strokeLinejoin="round"
      />
      <circle cx="16" cy="16" r="3.6" />
      <circle cx="23.6" cy="8.8" r="2.1" fill="var(--color-accent)" />
    </svg>
  )
}

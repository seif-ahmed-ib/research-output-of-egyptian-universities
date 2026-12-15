export function AtlasMark({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 32 32" className={className} aria-hidden fill="none">
      <path d="M16 3 L29 27 H3 Z" stroke="var(--gold)" strokeWidth="1.6" strokeLinejoin="round" />
      <path d="M16 11 L23.5 25 H8.5 Z" fill="var(--primary)" fillOpacity="0.18" stroke="var(--primary)" strokeWidth="1.2" />
      <circle cx="16" cy="19" r="1.8" fill="var(--gold)" />
    </svg>
  )
}

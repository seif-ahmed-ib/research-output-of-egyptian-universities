import { cn } from '@/lib/utils'
import type { Provenance } from '@/lib/data/types'

export function ProvenanceBadge({
  provenance,
  note,
  className,
}: {
  provenance: Provenance
  note?: string
  className?: string
}) {
  const verified = provenance === 'verified'
  return (
    <span
      title={note ?? (verified ? 'Verified project statistic' : 'Demonstration data — not a research finding')}
      className={cn(
        'inline-flex h-4 shrink-0 items-center rounded-sm px-1 font-mono text-[9px] font-medium uppercase tracking-wider',
        verified ? 'bg-primary/12 text-primary' : 'bg-gold/12 text-gold',
        className,
      )}
    >
      {verified ? 'Verified' : 'Demo'}
    </span>
  )
}

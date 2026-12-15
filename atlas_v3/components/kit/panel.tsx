import { cn } from '@/lib/utils'
import type { Provenance } from '@/lib/data/types'
import { ProvenanceBadge } from './provenance-badge'

export function Panel({
  title,
  eyebrow,
  provenance,
  note,
  actions,
  className,
  bodyClassName,
  children,
}: {
  title?: string
  eyebrow?: string
  provenance?: Provenance
  note?: string
  actions?: React.ReactNode
  className?: string
  bodyClassName?: string
  children: React.ReactNode
}) {
  return (
    <section className={cn('flex min-w-0 flex-col rounded-lg border border-border bg-card/70', className)}>
      {(title || actions) && (
        <header className="flex items-start justify-between gap-3 border-b border-border px-4 py-3">
          <div className="flex min-w-0 flex-col gap-0.5">
            {eyebrow && <span className="font-mono text-[10px] uppercase tracking-widest text-muted-foreground">{eyebrow}</span>}
            <div className="flex items-center gap-2">
              {title && <h2 className="min-w-0 break-words text-base font-semibold leading-snug text-foreground">{title}</h2>}
              {provenance && <ProvenanceBadge provenance={provenance} note={note} />}
            </div>
          </div>
          {actions && <div className="flex shrink-0 items-center gap-2">{actions}</div>}
        </header>
      )}
      <div className={cn('min-h-0 flex-1 p-4', bodyClassName)}>{children}</div>
    </section>
  )
}

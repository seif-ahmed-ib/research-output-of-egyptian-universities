import { crossrefStages } from '@/lib/data/crossref'
import { fmt } from '@/lib/format'

export function CrossrefCounts() {
  return (
    <dl aria-label="Crossref release reconciliation" className="grid grid-cols-2 gap-2 xl:grid-cols-4">
      {crossrefStages.map(({ label, value }) => (
        <div key={label} className="rounded border border-border bg-background/65 p-3">
          <dt className="text-xs leading-snug text-muted-foreground">{label}</dt>
          <dd className="mt-1 font-mono text-lg font-semibold text-foreground">{fmt(value)}</dd>
        </div>
      ))}
    </dl>
  )
}

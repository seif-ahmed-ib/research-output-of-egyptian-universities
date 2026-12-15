import { atlas } from '@/lib/data/adapter'
import { DERIVED } from '@/lib/data/verified'
import { fmt } from '@/lib/format'

export function HeadlineMetrics() {
  const s = atlas.summary().data
  const items = [
    { label: 'Unique publications', value: fmt(s.uniquePublications), sub: 'deduplicated across sources' },
    { label: 'Universities', value: fmt(s.universities), sub: 'ROR-resolved institutions' },
    { label: 'Work–university links', value: fmt(s.workUniversityLinks), sub: `${DERIVED.linksPerPublication.toFixed(2)} per publication` },
    { label: 'International publications', value: fmt(s.internationalPublications), sub: `${(DERIVED.internationalShare * 100).toFixed(1)}% of output` },
    { label: 'International partners', value: fmt(s.internationalPartners), sub: 'countries and territories' },
  ]
  return (
    <div className="grid grid-cols-2 overflow-hidden rounded-lg border border-border bg-card/70 md:grid-cols-3 xl:grid-cols-5">
      {items.map((it) => (
        <div
          key={it.label}
          className="flex flex-col gap-1 border-border p-4 [&:not(:last-child)]:border-r"
        >
          <span className="flex items-center gap-1.5 text-sm text-muted-foreground">
            <span className="size-1.5 rounded-full bg-primary" aria-hidden />
            {it.label}
          </span>
          <span className="tabular font-mono text-[28px] font-semibold tracking-tight text-foreground xl:text-[28px]">{it.value}</span>
          <span className="text-sm text-muted-foreground">{it.sub}</span>
        </div>
      ))}
    </div>
  )
}

import Link from 'next/link'
import { ArrowRight } from 'lucide-react'
import { InspectorSection, KeyValue } from '@/components/kit/workspace'
import { ProvenanceBadge } from '@/components/kit/provenance-badge'
import { CLASS_COLORS, COLLABORATION_EDGES, UNIVERSITY_BY_ID } from '@/lib/data/adapter'
import type { University } from '@/lib/data/types'
import { fmt, pct } from '@/lib/format'

export function UniversityInspector({ university: u }: { university: University }) {
  const partners = COLLABORATION_EDGES.filter((e) => e.source === u.id || e.target === u.id)
    .map((e) => ({ id: e.source === u.id ? e.target : e.source, shared: e.shared }))
    .sort((a, b) => b.shared - a.shared)
    .slice(0, 5)

  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-col gap-2">
        <span
          className="inline-flex w-fit items-center gap-1.5 rounded-sm px-1.5 py-0.5 font-mono text-[10px] uppercase tracking-wider"
          style={{ background: `${CLASS_COLORS[u.classification]}22`, color: CLASS_COLORS[u.classification] }}
        >
          {u.classification}
        </span>
        <h3 className="text-pretty text-lg font-semibold leading-snug text-foreground">{u.name}</h3>
        <p className="text-xs text-muted-foreground">
          {u.nameAr}
        </p>
        <ProvenanceBadge provenance="verified" className="w-fit" note="Saved work–university relationships" />
      </div>
      <InspectorSection title="Metrics">
        <KeyValue k="Publications" v={fmt(u.publications)} accent />
        <KeyValue k="International share" v={pct(u.internationalShare, 0)} />
        <KeyValue k="Citations / paper" v={u.citationsPerPaper?.toFixed(1) ?? 'Unavailable'} />
        <KeyValue k="Works with citations recorded" v={fmt(u.measuredCitations)} />
      </InspectorSection>
      <InspectorSection title="Leading topics">
        <div className="flex flex-wrap gap-1.5">
          {u.topTopics.map((t) => (
            <span key={t} className="rounded-sm border border-border px-2 py-0.5 text-xs text-foreground">
              {t}
            </span>
          ))}
        </div>
      </InspectorSection>
      <InspectorSection title="Strongest domestic partners">
        <ul className="flex flex-col gap-1.5">
          {partners.map((p) => (
            <li key={p.id} className="flex items-center justify-between text-xs">
              <span className="truncate text-foreground">{UNIVERSITY_BY_ID[p.id].name}</span>
              <span className="tabular font-mono text-muted-foreground">{p.shared}</span>
            </li>
          ))}
        </ul>
        <Link href="/collaboration" className="inline-flex items-center gap-1 text-xs text-primary hover:underline">
          Open in collaboration network <ArrowRight className="size-3" />
        </Link>
      </InspectorSection>
    </div>
  )
}

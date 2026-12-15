import { Panel } from '@/components/kit/panel'
import { ProvenanceBadge } from '@/components/kit/provenance-badge'
import { atlas } from '@/lib/data/adapter'
import { DERIVED } from '@/lib/data/verified'
import { fmt, pct } from '@/lib/format'

export function InternationalPanel() {
  const s = atlas.summary().data
  const partners = atlas.partnerCountries()
  const max = partners.data[0].publications
  const share = DERIVED.internationalShare
  const circumference = 2 * Math.PI * 54

  return (
    <Panel eyebrow="International collaboration" title="Reach beyond Egypt">
      <div className="grid gap-6 lg:grid-cols-[auto_1fr]">
        <div className="flex items-center gap-5">
          <svg viewBox="0 0 128 128" className="size-32" role="img" aria-label={`${pct(share)} internationally linked`}>
            <circle cx="64" cy="64" r="54" fill="none" stroke="var(--secondary)" strokeWidth="10" />
            <circle
              cx="64"
              cy="64"
              r="54"
              fill="none"
              stroke="var(--primary)"
              strokeWidth="10"
              strokeLinecap="round"
              strokeDasharray={`${circumference * share} ${circumference}`}
              transform="rotate(-90 64 64)"
            />
            <text x="64" y="68" textAnchor="middle" className="fill-foreground font-mono text-[20px]">
              {pct(share)}
            </text>
          </svg>
          <div className="flex flex-col gap-3">
            <div className="flex flex-col gap-0.5">
              <span className="flex items-center gap-2 text-xs text-muted-foreground">
                Internationally linked <ProvenanceBadge provenance="verified" />
              </span>
              <span className="tabular font-mono text-xl text-foreground">{fmt(s.internationalPublications)}</span>
            </div>
            <div className="flex flex-col gap-0.5">
              <span className="flex items-center gap-2 text-xs text-muted-foreground">
                Partner countries and territories <ProvenanceBadge provenance="verified" />
              </span>
              <span className="tabular font-mono text-xl text-foreground">{fmt(s.internationalPartners)}</span>
            </div>
            <div className="flex flex-col gap-0.5">
              <span className="text-xs text-muted-foreground">Domestic only</span>
              <span className="tabular font-mono text-sm text-foreground">{fmt(DERIVED.domesticOnlyPublications)}</span>
            </div>
          </div>
        </div>
        <div className="flex flex-col gap-2">
          <div className="flex items-center gap-2">
            <span className="text-xs text-muted-foreground">Leading partner countries and territories</span>
            <ProvenanceBadge provenance="verified" note={partners.note} />
          </div>
          <ul className="grid gap-x-6 gap-y-1.5 sm:grid-cols-2">
            {partners.data.map((p) => (
              <li key={p.code} className="grid grid-cols-[2rem_1fr_3.5rem] items-center gap-2 text-xs">
                <span className="font-mono text-muted-foreground">{p.code}</span>
                <span className="flex flex-col gap-1">
                  <span className="text-foreground">{p.name}</span>
                  <span className="h-1 overflow-hidden rounded-full bg-secondary">
                    <span className="block h-full rounded-full bg-emerald" style={{ width: `${(p.publications / max) * 100}%` }} />
                  </span>
                </span>
                <span className="tabular text-right font-mono text-foreground">{fmt(p.publications)}</span>
              </li>
            ))}
          </ul>
        </div>
      </div>
    </Panel>
  )
}

'use client'

import { useState } from 'react'
import { CrossrefCounts } from '@/components/kit/crossref-counts'
import { Panel } from '@/components/kit/panel'
import { atlas } from '@/lib/data/adapter'
import { fmt, pct } from '@/lib/format'
import { cn } from '@/lib/utils'

export function SourceIntegration() {
  const s = atlas.summary().data
  const { openAlexOnly, both, crossrefOnly } = s.sourceIntegration
  const total = openAlexOnly + both + crossrefOnly
  const [hover, setHover] = useState<string | null>(null)

  const segments = [
    { id: 'oa', label: 'OpenAlex only', value: openAlexOnly, color: 'var(--primary)' },
    { id: 'both', label: 'Both sources (merged on DOI)', value: both, color: 'var(--gold)' },
    { id: 'cr', label: 'Crossref only', value: crossrefOnly, color: 'var(--chart-4)' },
  ]

  return (
    <Panel
      eyebrow="Source integration"
      title="How 65,074 unique publications were assembled"
      provenance="verified"
      actions={<span className="tabular font-mono text-xs text-muted-foreground">Σ {fmt(total)}</span>}
    >
      <div className="flex flex-col gap-4">
        <div className="flex h-10 w-full overflow-hidden rounded-md" role="img" aria-label={`OpenAlex only ${fmt(openAlexOnly)}, both ${fmt(both)}, Crossref only ${fmt(crossrefOnly)}`}>
          {segments.map((seg) => (
            <div
              key={seg.id}
              onMouseEnter={() => setHover(seg.id)}
              onMouseLeave={() => setHover(null)}
              className={cn('h-full transition-opacity duration-200', hover && hover !== seg.id ? 'opacity-35' : 'opacity-100')}
              style={{ width: `${Math.max((seg.value / total) * 100, 0.6)}%`, background: seg.color }}
            />
          ))}
        </div>
        <div className="grid gap-3 sm:grid-cols-3">
          {segments.map((seg) => (
            <button
              key={seg.id}
              type="button"
              onMouseEnter={() => setHover(seg.id)}
              onMouseLeave={() => setHover(null)}
              onFocus={() => setHover(seg.id)}
              onBlur={() => setHover(null)}
              className={cn(
                'flex flex-col gap-1 rounded-md border p-3 text-left transition-colors',
                hover === seg.id ? 'border-foreground/20 bg-secondary' : 'border-border',
              )}
            >
              <span className="flex items-center gap-2 text-xs text-muted-foreground">
                <span className="size-2 rounded-sm" style={{ background: seg.color }} aria-hidden />
                {seg.label}
              </span>
              <span className="flex items-baseline gap-2">
                <span className="tabular font-mono text-xl text-foreground">{fmt(seg.value)}</span>
                <span className="tabular font-mono text-xs text-muted-foreground">{pct(seg.value / total, 2)}</span>
              </span>
            </button>
          ))}
        </div>
        <CrossrefCounts />
        <p className="text-sm leading-relaxed text-muted-foreground">
          {'OpenAlex supplies '}
          <span className="text-foreground">{fmt(openAlexOnly + both)}</span>
          {' cleaned records and Crossref '}
          <span className="text-foreground">{fmt(crossrefOnly + both)}</span>
          {' cleaned records. The '}
          <span className="text-gold">{fmt(both)}</span>
          {' overlapping works are collapsed into single records, so the union equals '}
          <span className="text-foreground">{fmt(total)}</span>
          {' — not the naive sum of '}
          <span className="text-foreground">{fmt(openAlexOnly + 2 * both + crossrefOnly)}</span>.
        </p>
      </div>
    </Panel>
  )
}

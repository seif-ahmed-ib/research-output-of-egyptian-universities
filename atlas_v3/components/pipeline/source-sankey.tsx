'use client'

import { useState } from 'react'
import { Panel } from '@/components/kit/panel'
import { atlas } from '@/lib/data/adapter'
import { DERIVED } from '@/lib/data/verified'
import { fmt } from '@/lib/format'

type Node = { id: string; label: string; value: number; x: number; y: number; h: number; color: string }
type Link = { from: string; to: string; value: number; color: string }

export function SourceSankey() {
  const s = atlas.summary().data
  const { openAlexOnly, both, crossrefOnly } = s.sourceIntegration
  const [hover, setHover] = useState<string | null>(null)

  const scale = 220 / s.uniquePublications
  const h = (v: number) => Math.max(v * scale, 3)

  const nodes: Node[] = [
    { id: 'openalex', label: 'OpenAlex cleaned', value: DERIVED.openAlexRecords, x: 20, y: 20, h: h(DERIVED.openAlexRecords), color: 'var(--primary)' },
    { id: 'crossref', label: 'Crossref cleaned', value: DERIVED.crossrefRecords, x: 20, y: 262, h: h(DERIVED.crossrefRecords), color: 'var(--chart-4)' },
    { id: 'oa-only', label: 'OpenAlex only', value: openAlexOnly, x: 330, y: 10, h: h(openAlexOnly), color: 'var(--primary)' },
    { id: 'both', label: 'Both (DOI merge)', value: both, x: 330, y: 230, h: h(both), color: 'var(--gold)' },
    { id: 'cr-only', label: 'Crossref only', value: crossrefOnly, x: 330, y: 278, h: h(crossrefOnly), color: 'var(--chart-4)' },
    { id: 'works', label: 'Unique works', value: s.uniquePublications, x: 640, y: 40, h: h(s.uniquePublications), color: 'var(--emerald)' },
  ]
  const byId = Object.fromEntries(nodes.map((n) => [n.id, n]))

  const links: Link[] = [
    { from: 'openalex', to: 'oa-only', value: openAlexOnly, color: 'var(--primary)' },
    { from: 'openalex', to: 'both', value: both, color: 'var(--gold)' },
    { from: 'crossref', to: 'both', value: both, color: 'var(--gold)' },
    { from: 'crossref', to: 'cr-only', value: crossrefOnly, color: 'var(--chart-4)' },
    { from: 'oa-only', to: 'works', value: openAlexOnly, color: 'var(--primary)' },
    { from: 'both', to: 'works', value: both, color: 'var(--gold)' },
    { from: 'cr-only', to: 'works', value: crossrefOnly, color: 'var(--chart-4)' },
  ]

  const outOffset: Record<string, number> = {}
  const inOffset: Record<string, number> = {}
  const W = 12
  const paths = links.map((l, i) => {
    const a = byId[l.from]
    const b = byId[l.to]
    const lh = h(l.value)
    const y0 = a.y + (outOffset[l.from] ?? 0)
    const y1 = b.y + (inOffset[l.to] ?? 0)
    outOffset[l.from] = (outOffset[l.from] ?? 0) + lh
    inOffset[l.to] = (inOffset[l.to] ?? 0) + (l.to === 'both' ? lh / 2 : lh)
    const x0 = a.x + W
    const x1 = b.x
    const mx = (x0 + x1) / 2
    const bandH = l.to === 'both' ? lh / 2 : lh
    const d = `M ${x0} ${y0} C ${mx} ${y0}, ${mx} ${y1}, ${x1} ${y1} L ${x1} ${y1 + bandH} C ${mx} ${y1 + bandH}, ${mx} ${y0 + lh}, ${x0} ${y0 + lh} Z`
    return { key: `${l.from}-${l.to}-${i}`, d, l }
  })

  return (
    <Panel
      eyebrow="Branching data flow"
      title="Source integration Sankey"
      provenance="verified"
      actions={<span className="text-xs text-muted-foreground">Hover a node to trace its flows</span>}
    >
      <svg viewBox="0 0 800 300" className="h-auto w-full" role="img" aria-label="Sankey diagram of OpenAlex and Crossref records merging into unique works">
        {paths.map(({ key, d, l }) => {
          const lit = !hover || hover === l.from || hover === l.to
          return <path key={key} d={d} fill={l.color} fillOpacity={lit ? 0.32 : 0.06} style={{ transition: 'fill-opacity 250ms' }} />
        })}
        {nodes.map((n) => (
          <g
            key={n.id}
            onMouseEnter={() => setHover(n.id)}
            onMouseLeave={() => setHover(null)}
            className="cursor-pointer"
            tabIndex={0}
            onFocus={() => setHover(n.id)}
            onBlur={() => setHover(null)}
            role="group"
            aria-label={`${n.label}: ${fmt(n.value)}`}
          >
            <rect x={n.x} y={n.y} width={W} height={n.h} rx={2} fill={n.color} />
            <text
              x={n.id === 'works' ? n.x - 8 : n.x + W + 8}
              y={n.y + Math.min(n.h / 2, 14) + 4}
              textAnchor={n.id === 'works' ? 'end' : 'start'}
              className="fill-foreground text-[12px] font-medium"
            >
              {n.label}
            </text>
            <text
              x={n.id === 'works' ? n.x - 8 : n.x + W + 8}
              y={n.y + Math.min(n.h / 2, 14) + 18}
              textAnchor={n.id === 'works' ? 'end' : 'start'}
              className="fill-muted-foreground font-mono text-[11px]"
            >
              {fmt(n.value)}
            </text>
          </g>
        ))}
      </svg>
    </Panel>
  )
}

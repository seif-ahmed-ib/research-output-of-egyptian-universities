'use client'

import { Panel } from '@/components/kit/panel'
import { atlas } from '@/lib/data/adapter'
import { fmt, pct } from '@/lib/format'
import { cn } from '@/lib/utils'

const PALETTE = ['var(--primary)', 'var(--emerald)', 'var(--gold)', 'var(--chart-4)', 'var(--chart-5)']

export function TopicDistribution({ active, onSelect }: { active: string | null; onSelect: (t: string | null) => void }) {
  const { data, note } = atlas.topics()
  const sorted = [...data].sort((a, b) => b.publications - a.publications)
  const total = sorted.reduce((s, t) => s + t.publications, 0)

  const R = 78
  const r = 52
  let angle = -Math.PI / 2
  const arcs = sorted.map((t, i) => {
    const sweep = (t.publications / total) * Math.PI * 2
    const a0 = angle + 0.008
    const a1 = angle + sweep - 0.008
    angle += sweep
    const large = a1 - a0 > Math.PI ? 1 : 0
    const p = (rad: number, a: number) => `${100 + rad * Math.cos(a)} ${100 + rad * Math.sin(a)}`
    const d = `M ${p(R, a0)} A ${R} ${R} 0 ${large} 1 ${p(R, a1)} L ${p(r, a1)} A ${r} ${r} 0 ${large} 0 ${p(r, a0)} Z`
    return { t, d, color: PALETTE[i % PALETTE.length] }
  })
  const activeTopic = sorted.find((t) => t.name === active)

  return (
    <Panel
      eyebrow="Research topic distribution"
      title="Where output concentrates"
      provenance="verified"
      note={note}
      actions={
        active ? (
          <button type="button" onClick={() => onSelect(null)} className="text-xs text-primary hover:underline">
            Clear filter
          </button>
        ) : (
          <span className="text-xs text-muted-foreground">Click to filter rankings</span>
        )
      }
    >
      <div className="flex flex-col items-center gap-4 sm:flex-row sm:items-start">
        <svg viewBox="0 0 200 200" className="size-44 shrink-0" role="img" aria-label="Topic share donut chart">
          {arcs.map(({ t, d, color }) => (
            <path
              key={t.id}
              d={d}
              fill={color}
              opacity={active && active !== t.name ? 0.2 : 0.9}
              className="cursor-pointer transition-opacity duration-300"
              onClick={() => onSelect(active === t.name ? null : t.name)}
            />
          ))}
          <text x="100" y="96" textAnchor="middle" className="fill-foreground font-mono text-[18px]">
            {activeTopic ? pct(activeTopic.publications / total, 1) : fmt(total)}
          </text>
          <text x="100" y="114" textAnchor="middle" className="fill-muted-foreground text-[9px]">
            {activeTopic ? 'of topic links' : 'topic links'}
          </text>
        </svg>
        <ul className="grid w-full grid-cols-1 gap-0.5 sm:grid-cols-2">
          {arcs.map(({ t, color }) => (
            <li key={t.id}>
              <button
                type="button"
                onClick={() => onSelect(active === t.name ? null : t.name)}
                aria-pressed={active === t.name}
                className={cn(
                  'flex w-full items-center justify-between gap-2 rounded px-2 py-1.5 text-left text-xs transition-colors',
                  active === t.name ? 'bg-secondary text-foreground' : 'text-muted-foreground hover:bg-secondary/50 hover:text-foreground',
                )}
              >
                <span className="flex min-w-0 items-center gap-2">
                  <span className="size-2 shrink-0 rounded-sm" style={{ background: color }} aria-hidden />
                  <span className="truncate">{t.name}</span>
                </span>
                <span className="tabular font-mono">{pct(t.publications / total, 0)}</span>
              </button>
            </li>
          ))}
        </ul>
      </div>
    </Panel>
  )
}

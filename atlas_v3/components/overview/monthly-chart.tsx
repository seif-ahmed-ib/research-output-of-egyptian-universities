'use client'

import { useState } from 'react'
import { Panel } from '@/components/kit/panel'
import { Segmented } from '@/components/kit/segmented'
import { atlas, release } from '@/lib/data/adapter'
import { fmt } from '@/lib/format'

export function MonthlyChart({ className }: { className?: string }) {
  const { data, note } = atlas.monthly()
  const [mode, setMode] = useState<'monthly' | 'cumulative'>('monthly')
  const [hover, setHover] = useState<number | null>(null)

  let running = 0
  const series = data.map((d) => {
    running += d.value
    return { month: d.month, value: mode === 'monthly' ? d.value : running }
  })
  const max = Math.max(...series.map((d) => d.value))
  const W = 600
  const H = 200
  const pad = { l: 44, r: 8, t: 12, b: 24 }
  const iw = W - pad.l - pad.r
  const ih = H - pad.t - pad.b
  const bw = iw / series.length
  const ticks = [0, 0.25, 0.5, 0.75, 1].map((t) => Math.round(max * t))
  const active = hover !== null ? series[hover] : null

  return (
    <Panel
      className={className}
      eyebrow="Publication statistics"
      title="Output across 2025"
      provenance="verified"
      note={note}
      actions={
        <Segmented
          label="Series mode"
          size="xs"
          value={mode}
          onChange={setMode}
          options={[
            { value: 'monthly', label: 'Monthly' },
            { value: 'cumulative', label: 'Cumulative' },
          ]}
        />
      }
    >
      <div className="flex flex-col gap-2">
        <div className="flex items-baseline gap-2 text-xs text-muted-foreground">
          <span className="tabular font-mono text-lg text-foreground">{active ? fmt(active.value) : fmt(running)}</span>
          <span>{active ? `${active.month} 2025` : 'dated to month or day in 2025'}</span>
        </div>
        <p className="text-xs text-muted-foreground">{fmt(Object.values(release.undated).reduce<number>((sum, n) => sum + Number(n), 0))} publications without a known month</p>
        <svg viewBox={`0 0 ${W} ${H}`} className="h-auto w-full" role="img" aria-label="Publications per month in 2025">
          {ticks.map((t) => {
            const y = pad.t + ih - (t / max) * ih
            return (
              <g key={t}>
                <line x1={pad.l} x2={W - pad.r} y1={y} y2={y} stroke="var(--border)" />
                <text x={pad.l - 6} y={y + 3} textAnchor="end" className="fill-muted-foreground font-mono text-[9px]">
                  {t >= 1000 ? `${Math.round(t / 1000)}k` : t}
                </text>
              </g>
            )
          })}
          {series.map((d, i) => {
            const h = (d.value / max) * ih
            const x = pad.l + i * bw + bw * 0.18
            const y = pad.t + ih - h
            const isHover = hover === i
            return (
              <g key={d.month} onMouseEnter={() => setHover(i)} onMouseLeave={() => setHover(null)} tabIndex={0} onFocus={() => setHover(i)} onBlur={() => setHover(null)}>
                <rect x={pad.l + i * bw} y={pad.t} width={bw} height={ih} fill="transparent" />
                <rect
                  x={x}
                  y={y}
                  width={bw * 0.64}
                  height={h}
                  rx={2}
                  fill={isHover ? 'var(--gold)' : 'var(--primary)'}
                  fillOpacity={hover === null || isHover ? 0.85 : 0.35}
                  style={{ transition: 'all 300ms ease' }}
                />
                <text x={pad.l + i * bw + bw / 2} y={H - 8} textAnchor="middle" className="fill-muted-foreground font-mono text-[9px]">
                  {d.month}
                </text>
              </g>
            )
          })}
        </svg>
      </div>
    </Panel>
  )
}


'use client'

import { useMemo, useState } from 'react'
import { Panel } from '@/components/kit/panel'
import { Segmented } from '@/components/kit/segmented'
import { atlas } from '@/lib/data/adapter'
import { CLASS_COLORS } from '@/lib/data/adapter'
import type { University } from '@/lib/data/types'
import { fmt, pct } from '@/lib/format'
import { cn } from '@/lib/utils'

type Metric = 'publications' | 'internationalShare' | 'citationsPerPaper'

const METRICS: Record<Metric, { label: string; format: (u: University) => string }> = {
  publications: { label: 'Publications', format: (u) => fmt(u.publications) },
  internationalShare: { label: 'Intl. share', format: (u) => pct(u.internationalShare, 0) },
  citationsPerPaper: { label: 'Cites / paper', format: (u) => u.citationsPerPaper?.toFixed(1) ?? 'Unavailable' },
}

export function UniversityRankings({
  selectedId,
  onSelect,
  topic,
}: {
  selectedId: string
  onSelect: (id: string) => void
  topic: string | null
}) {
  const { data, note } = atlas.universities()
  const [metric, setMetric] = useState<Metric>('publications')

  const ranked = useMemo(() => {
    const list = topic ? data.filter((u) => (u.topicCounts[topic] ?? 0) > 0) : data
    return [...list].sort((a, b) => (b[metric] ?? -1) - (a[metric] ?? -1))
  }, [data, metric, topic])
  const max = ranked[0]?.[metric] || 1

  return (
    <Panel
      eyebrow="University rankings"
      title={topic ? `Top in ${topic}` : 'All institutions'}
      provenance="verified"
      note={note}
      actions={
        <Segmented
          label="Ranking metric"
          size="xs"
          value={metric}
          onChange={setMetric}
          options={(Object.keys(METRICS) as Metric[]).map((m) => ({ value: m, label: METRICS[m].label }))}
        />
      }
      bodyClassName="p-2"
    >
      <ol className="flex max-h-[26rem] flex-col overflow-y-auto">
        {ranked.map((u, i) => (
          <li key={u.id}>
            <button
              type="button"
              onClick={() => onSelect(u.id)}
              aria-pressed={u.id === selectedId}
              className={cn(
                'grid w-full grid-cols-[1.5rem_1fr_7rem_3.5rem] items-center gap-3 rounded-md px-2 py-2 text-left text-sm transition-colors',
                u.id === selectedId ? 'bg-secondary' : 'hover:bg-secondary/50',
              )}
            >
              <span className={cn('tabular font-mono text-xs', i < 3 ? 'text-gold' : 'text-muted-foreground')}>{i + 1}</span>
              <span className="flex min-w-0 items-center gap-2">
                <span className="size-2 shrink-0 rounded-full" style={{ background: CLASS_COLORS[u.classification] }} aria-hidden />
                <span className="truncate text-foreground">{u.name}</span>
              </span>
              <span className="h-1.5 overflow-hidden rounded-full bg-background">
                <span
                  className="block h-full rounded-full bg-primary transition-[width] duration-500"
                  style={{ width: `${((u[metric] ?? 0) / max) * 100}%` }}
                />
              </span>
              <span className="tabular text-right font-mono text-xs text-foreground">{METRICS[metric].format(u)}</span>
            </button>
          </li>
        ))}
        {ranked.length === 0 && <li className="p-4 text-sm text-muted-foreground">No institutions for this topic.</li>}
      </ol>
    </Panel>
  )
}

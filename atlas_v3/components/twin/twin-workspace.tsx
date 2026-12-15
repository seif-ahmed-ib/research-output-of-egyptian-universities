'use client'

import dynamic from 'next/dynamic'
import { useRef, useState } from 'react'
import { GitCompareArrows, MousePointerClick, X } from 'lucide-react'
import { SplitWorkspace, InspectorSection, KeyValue } from '@/components/kit/workspace'
import { Segmented } from '@/components/kit/segmented'
import { ProvenanceBadge } from '@/components/kit/provenance-badge'
import { atlas } from '@/lib/data/adapter'
import { CLASS_COLORS } from '@/lib/data/adapter'
import { FullscreenButton } from '@/components/kit/fullscreen-button'
import type { CameraRequest } from './camera-navigation'
import { GraphicsBoundary } from './graphics-boundary'
import type { University, UniversityClass } from '@/lib/data/types'
import { fmt, pct } from '@/lib/format'
import { cn } from '@/lib/utils'
import type { TwinMetric } from './layout'

const TwinScene = dynamic(() => import('./twin-scene').then((m) => m.TwinScene), {
  ssr: false,
  loading: () => (
    <div className="flex h-full items-center justify-center font-mono text-xs text-muted-foreground">Building research city…</div>
  ),
})

const METRIC_FORMAT: Record<TwinMetric, { label: string; units: string; tick: (value: number) => string; format: (u: University) => string }> = {
  publications: { label: 'Publications', units: 'distinct publications', tick: (value) => fmt(Math.round(value)), format: (u) => `${fmt(u.publications)} pubs` },
  internationalShare: { label: 'Intl. share', units: 'international share', tick: (value) => pct(value, 1), format: (u) => `${pct(u.internationalShare, 0)} intl` },
  citationsPerPaper: { label: 'Cites / paper', units: 'citations per measured publication', tick: (value) => value.toFixed(1), format: (u) => `${u.citationsPerPaper?.toFixed(1) ?? 'Unavailable'} cites` },
}

const CLASSES = ['All', ...new Set(atlas.universities().data.map((u) => u.classification))]

export function TwinWorkspace() {
  const { data: universities, note } = atlas.universities()
  const [metric, setMetric] = useState<TwinMetric>('publications')
  const [selectedId, setSelectedId] = useState<string | null>(universities[0].id)
  const [compareMode, setCompareMode] = useState(false)
  const [compareIds, setCompareIds] = useState<string[]>([])
  const [classFilter, setClassFilter] = useState<UniversityClass | 'All'>('All')

  const viewport = useRef<HTMLDivElement>(null)
  const [cameraRequest, setCameraRequest] = useState<CameraRequest | null>(null)
  const [cameraStatus, setCameraStatus] = useState('')
  const [cameraReady, setCameraReady] = useState(false)
  const [quality, setQuality] = useState('Auto')
  const visible = universities.filter((u) => classFilter === 'All' || u.classification === classFilter)
  const scale = METRIC_FORMAT[metric]
  const maximum = Math.max(...universities.map((university) => university[metric] ?? 0))
  const requestCamera = (action: CameraRequest['action']) => {
    setCameraStatus('')
    setCameraRequest((previous) => ({ action, id: (previous?.id ?? 0) + 1 }))
  }
  const changeClass = (group: UniversityClass) => {
    const allowed = universities.filter((u) => group === 'All' || u.classification === group)
    setClassFilter(group)
    setSelectedId((id) => allowed.some((u) => u.id === id) ? id : allowed[0]?.id ?? null)
    setCompareIds((ids) => ids.filter((id) => allowed.some((u) => u.id === id)))
  }
  const fallback = (
    <div className="flex h-full flex-col justify-center gap-3 px-6">
      <p className="text-sm text-muted-foreground">2D campus view · select any university below to inspect or compare.</p>
      <div className="grid max-h-[60%] grid-cols-2 gap-2 overflow-auto md:grid-cols-3">
        {visible.map((u) => <button type="button" key={u.id} onClick={() => handleSelect(u.id, false)}
          className="rounded border border-border bg-card p-2 text-left text-xs" style={{ borderLeftColor: CLASS_COLORS[u.classification] }}>
          {u.name}<span className="block text-primary">{METRIC_FORMAT[metric].format(u)}</span>
        </button>)}
      </div>
    </div>
  )

  const handleSelect = (id: string, additive: boolean) => {
    if (compareMode || additive) {
      setCompareIds((ids) => (ids.includes(id) ? ids.filter((x) => x !== id) : [...ids, id].slice(-3)))
      return
    }
    setSelectedId(id)
  }

  const selected = universities.find((u) => u.id === selectedId) ?? null
  const compared = universities.filter((u) => compareIds.includes(u.id))

  return (
    <SplitWorkspace
      inspectorTitle={compareMode ? 'Comparison' : 'Campus inspector'}
      inspector={
        compareMode ? (
          <ComparePanel universities={compared} onRemove={(id) => setCompareIds((ids) => ids.filter((x) => x !== id))} />
        ) : selected ? (
          <CampusDetail u={selected} />
        ) : (
          <p className="text-sm text-muted-foreground">Click a campus to inspect it.</p>
        )
      }
    >
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-col gap-1">
          <span className="font-mono text-[11px] uppercase tracking-widest text-gold">University digital twin</span>
          <h2 className="flex items-center gap-2 text-2xl font-semibold tracking-tight text-foreground">
            Research city <ProvenanceBadge provenance="verified" note={note} />
          </h2>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Segmented
            label="Height metric"
            value={metric}
            onChange={setMetric}
            options={(Object.keys(METRIC_FORMAT) as TwinMetric[]).map((m) => ({ value: m, label: METRIC_FORMAT[m].label }))}
          />
          <label className="text-xs text-muted-foreground">Graphics{' '}
            <select className="rounded border border-border bg-card p-1" value={quality} onChange={(e) => {
              if (e.target.value === '2D') { setCameraRequest(null); setCameraReady(false) }
              setQuality(e.target.value)
            }}>
              <option>Auto</option><option>Low</option><option>High</option><option>2D</option>
            </select>
          </label>
          <button
            type="button"
            aria-pressed={compareMode}
            onClick={() => setCompareMode((c) => !c)}
            className={cn(
              'inline-flex h-8 items-center gap-1.5 rounded-md border px-3 text-xs font-medium transition-colors',
              compareMode ? 'border-primary bg-primary text-primary-foreground' : 'border-border text-foreground hover:bg-secondary',
            )}
          >
            <GitCompareArrows className="size-3.5" />
            Compare {compareIds.length > 0 && `(${compareIds.length})`}
          </button>
        </div>
      </div>

      <div ref={viewport} className="relative h-[calc(100dvh-12rem)] min-h-[440px] overflow-hidden rounded-lg border border-border bg-background [&:fullscreen]:h-screen">
        {quality === '2D' ? fallback : <GraphicsBoundary fallback={fallback}><TwinScene
          universities={universities}
          metric={metric}
          selectedId={compareMode ? null : selectedId}
          compareIds={compareIds}
          visibleIds={visible.map((u) => u.id)}
          quality={quality}
          cameraRequest={cameraRequest}
          onCameraApplied={(action) => setCameraStatus(action === 'fit' ? 'Fitted visible campuses' : 'Camera reset')}
          onCameraReady={() => setCameraReady(true)}
          fallback={fallback}
          formatMetric={METRIC_FORMAT[metric].format}
          onSelect={handleSelect}
          onClear={() => !compareMode && setSelectedId(null)}
        /></GraphicsBoundary>}
        <div className="pointer-events-none absolute inset-x-3 top-3 flex flex-wrap items-start justify-between gap-2">
          <div className="pointer-events-auto flex flex-wrap gap-1 rounded-md border border-border bg-popover/90 p-1 backdrop-blur">
            {CLASSES.map((c) => (
              <button
                key={c}
                type="button"
                aria-pressed={classFilter === c}
                onClick={() => changeClass(c)}
                className={cn(
                  'flex items-center gap-1.5 rounded px-2 py-1 text-[11px] transition-colors',
                  classFilter === c ? 'bg-secondary text-foreground' : 'text-muted-foreground hover:text-foreground',
                )}
              >
                {c !== 'All' && <span className="size-2 rounded-full" style={{ background: CLASS_COLORS[c] }} aria-hidden />}
                {c}
              </button>
            ))}
          </div>
          <div className="pointer-events-auto flex flex-wrap gap-1 rounded-md bg-popover/95 p-1" role="group" aria-label="Camera controls">
            <button type="button" disabled={!cameraReady} onClick={() => requestCamera('reset')}
              className="rounded border border-border px-3 py-2 text-sm disabled:opacity-50">Reset Camera</button>
            <button type="button" disabled={!cameraReady} onClick={() => requestCamera('fit')}
              title="Fit all campuses visible under the active filter" className="rounded border border-border px-3 py-2 text-sm disabled:opacity-50">Fit All</button>
            <FullscreenButton target={viewport} />
          </div>
        </div>
        <div className="pointer-events-none absolute bottom-12 left-3 w-56 rounded-md border border-border bg-popover/95 p-2"
          role="group" aria-label="Tower height scale">
          <p className="text-xs font-semibold text-foreground">Tower height · {scale.units}</p>
          <div className="my-1 h-1 rounded bg-linear-to-r from-secondary to-primary" />
          <div className="flex justify-between gap-2 font-mono text-xs text-foreground">
            {[0, maximum / 2, maximum].map((value, index) => <span key={index}>{scale.tick(value)}</span>)}
          </div>
          <p aria-live="polite" className="sr-only">{cameraStatus}</p>
        </div>
        <div className="pointer-events-none absolute bottom-3 left-3 flex items-center gap-2 rounded-md border border-border bg-popover/90 px-3 py-1.5 text-[11px] text-muted-foreground backdrop-blur">
          <MousePointerClick className="size-3.5 text-primary" />
          {compareMode ? 'Click campuses to add up to 3 to the comparison' : 'Drag to rotate · scroll to zoom · click a campus · gold arcs show top collaborations'}
        </div>
      </div>

      <div className="flex flex-wrap gap-1.5" role="group" aria-label="Quick select university">
        {visible.map((u) => (
          <button
            key={u.id}
            type="button"
            aria-pressed={compareMode ? compareIds.includes(u.id) : u.id === selectedId}
            onClick={() => handleSelect(u.id, false)}
            className={cn(
              'rounded-sm border px-2 py-1 font-mono text-[11px] transition-colors',
              (compareMode ? compareIds.includes(u.id) : u.id === selectedId)
                ? 'border-primary bg-primary/15 text-primary'
                : 'border-border text-muted-foreground hover:text-foreground',
            )}
          >
            {u.name}
          </button>
        ))}
      </div>
    </SplitWorkspace>
  )
}

function CampusDetail({ u }: { u: University }) {
  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-col gap-1.5">
        <span className="flex items-center gap-2 font-mono text-[10px] uppercase tracking-wider" style={{ color: CLASS_COLORS[u.classification] }}>
          <span className="size-2 rounded-full" style={{ background: CLASS_COLORS[u.classification] }} aria-hidden />
          {u.classification}
        </span>
        <h3 className="text-pretty text-lg font-semibold leading-snug text-foreground">{u.name}</h3>
        <span className="text-xs text-muted-foreground">
          {u.nameAr}
        </span>
      </div>
      <InspectorSection title="Verified metrics">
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
      <InspectorSection title="Architecture key">
        <p className="text-xs leading-relaxed text-muted-foreground">
          Tower height encodes the selected metric. Campus placement groups institutions by their saved classification.
        </p>
      </InspectorSection>
    </div>
  )
}

function ComparePanel({ universities, onRemove }: { universities: University[]; onRemove: (id: string) => void }) {
  if (universities.length === 0) {
    return <p className="text-sm leading-relaxed text-muted-foreground">Click up to three campuses in the city to compare them side by side.</p>
  }
  const rows: { label: string; get: (u: University) => number | null; format: (n: number | null) => string }[] = [
    { label: 'Publications', get: (u) => u.publications, format: fmt },
    { label: 'International share', get: (u) => u.internationalShare, format: (n) => pct(n, 0) },
    { label: 'Citations / paper', get: (u) => u.citationsPerPaper, format: (n) => n?.toFixed(1) ?? 'Unavailable' },
  ]
  return (
    <div className="flex flex-col gap-4">
      <ul className="flex flex-col gap-1.5">
        {universities.map((u) => (
          <li key={u.id} className="flex items-center justify-between gap-2 rounded-md bg-background/60 px-2 py-1.5 text-xs">
            <span className="flex min-w-0 items-center gap-2">
              <span className="size-2 shrink-0 rounded-full" style={{ background: CLASS_COLORS[u.classification] }} aria-hidden />
              <span className="truncate text-foreground">{u.name}</span>
            </span>
            <button type="button" aria-label={`Remove ${u.name}`} onClick={() => onRemove(u.id)} className="text-muted-foreground hover:text-foreground">
              <X className="size-3.5" />
            </button>
          </li>
        ))}
      </ul>
      {rows.map((r) => {
        const max = Math.max(...universities.map((u) => r.get(u) ?? 0)) || 1
        return (
          <InspectorSection key={r.label} title={r.label}>
            {universities.map((u) => (
              <div key={u.id} className="grid grid-cols-[3.5rem_1fr_3rem] items-center gap-2 text-xs">
                <span className="font-mono text-muted-foreground">{u.name}</span>
                <span className="h-1.5 overflow-hidden rounded-full bg-secondary">
                  <span className="block h-full rounded-full" style={{ width: `${((r.get(u) ?? 0) / max) * 100}%`, background: CLASS_COLORS[u.classification] }} />
                </span>
                <span className="tabular text-right font-mono text-foreground">{r.format(r.get(u))}</span>
              </div>
            ))}
          </InspectorSection>
        )
      })}
    </div>
  )
}


'use client'

import Link from 'next/link'
import { useEffect, useState } from 'react'
import { atlas, CLASS_COLORS, UNIVERSITY_BY_ID } from '@/lib/data/adapter'
import { api } from '@/lib/data/api'
import type { Publication } from '@/lib/data/types'
import { fmt } from '@/lib/format'
import { Panel } from '@/components/kit/panel'
import { KeyValue, PageIntro, SplitWorkspace } from '@/components/kit/workspace'

type Results = { total: number; items: Pick<Publication, 'work_id' | 'title' | 'doi' | 'publication_date' | 'source_presence'>[] }

const universities = atlas.universities().data
const edges = atlas.collaborations().data
const topics = atlas.topics().data
const groups = [...new Set(universities.map((u) => u.classification))].sort()

export function CollaborationWorkspace() {
  const [group, setGroup] = useState('')
  const [focus, setFocus] = useState(universities[0].id)
  const [partner, setPartner] = useState('')
  const [minimum, setMinimum] = useState(1)
  const [topic, setTopic] = useState('')
  const [page, setPage] = useState(1)
  const [results, setResults] = useState<Results>()
  const [error, setError] = useState('')
  const options = universities.filter((u) => !group || u.classification === group)
  const allowed = new Set(options.map((u) => u.id))
  const connections = edges.filter((e) =>
    (e.source === focus || e.target === focus) && e.shared >= minimum && allowed.has(e.source) && allowed.has(e.target)
  ).map((e) => ({ id: e.source === focus ? e.target : e.source, shared: e.shared }))
    .sort((a, b) => b.shared - a.shared)
  const selected = connections.find((e) => e.id === partner)
  const shown = connections.slice(0, 12)
  const graph = selected && !shown.some((edge) => edge.id === partner) ? [...shown.slice(0, 11), selected] : shown

  useEffect(() => {
    if (!partner) return
    const controller = new AbortController()
    api<Results>('research-records', { pair: [focus, partner].join(','), page: String(page), ...(topic ? { topic } : {}) }, controller.signal)
      .then(setResults, (reason: Error) => { if (!controller.signal.aborted) setError(reason.message) })
    return () => controller.abort()
  }, [focus, partner, topic, page])

  function resetRecords() {
    setPage(1)
    setResults(undefined)
    setError('')
  }

  function selectPartner(id: string) {
    if (id !== partner) {
      setPartner(id)
      resetRecords()
    }
  }

  return (
    <SplitWorkspace inspectorTitle="Collaboration detail" inspector={<div className="space-y-3">
      <h3 className="text-sm font-semibold">{UNIVERSITY_BY_ID[focus]?.name}</h3>
      <KeyValue k="Visible partners" v={connections.length} />
      {selected && <>
        <h3 className="text-sm font-semibold">{UNIVERSITY_BY_ID[partner].name}</h3>
        <KeyValue k="Distinct shared works" v={fmt(selected.shared)} accent />
      </>}
      <label className="block text-xs text-muted-foreground">Select partner
        <select value={partner} onChange={(event) => selectPartner(event.target.value)}
          className="mt-1 block w-full rounded border border-border bg-background p-2 text-foreground">
          <option value="">Choose a partner</option>
          {connections.map((edge) => <option key={edge.id} value={edge.id}>{UNIVERSITY_BY_ID[edge.id].name} ({fmt(edge.shared)})</option>)}
        </select>
      </label>
      <ol className="space-y-1">{connections.slice(0, 10).map((edge) => (
        <li key={edge.id}><button type="button" aria-pressed={edge.id === partner} onClick={() => selectPartner(edge.id)}
          className="flex w-full justify-between gap-2 rounded border border-border p-2 text-left text-xs aria-pressed:border-primary">
          <span>{UNIVERSITY_BY_ID[edge.id].name}</span><span className="text-primary">{fmt(edge.shared)}</span>
        </button></li>
      ))}</ol>
    </div>}>
      <PageIntro eyebrow="Collaboration intelligence" title="Institutional co-authorship network"
        description="Select a university and partner to inspect their distinct shared publications. Every edge uses the final work–university table." />
      <div className="flex flex-wrap gap-3 text-sm">
        <label>Classification{' '}<select className="rounded border border-border bg-background p-1" value={group} onChange={(event) => {
          const next = event.target.value
          setGroup(next)
          if (next && UNIVERSITY_BY_ID[focus].classification !== next) setFocus(universities.find((u) => u.classification === next)!.id)
          setPartner('')
          resetRecords()
        }}><option value="">All</option>{groups.map((name) => <option key={name}>{name}</option>)}</select></label>
        <label>University{' '}<select className="max-w-64 rounded border border-border bg-background p-1" value={focus} onChange={(event) => {
          setFocus(event.target.value); setPartner(''); resetRecords()
        }}>{options.map((u) => <option value={u.id} key={u.id}>{u.name}</option>)}</select></label>
        <label>Minimum shared{' '}<select className="rounded border border-border bg-background p-1" value={minimum} onChange={(event) => {
          const next = Number(event.target.value)
          setMinimum(next)
          if ((selected?.shared ?? 0) < next) { setPartner(''); resetRecords() }
        }}>{[1, 40, 100, 500].map((n) => <option key={n}>{n}</option>)}</select></label>
      </div>
      <Panel title="Network" eyebrow="Up to 12 strongest visible links" provenance="verified">
        <svg viewBox="0 0 720 430" className="mx-auto w-full max-h-[52vh]" aria-label="University collaboration network">
          <ellipse cx={360} cy={215} rx={205} ry={160} fill="none" stroke="var(--border)" strokeDasharray="2 6" />
          {graph.map((edge, index) => {
            const angle = index * Math.PI * 2 / graph.length - Math.PI / 2
            const x = 360 + 205 * Math.cos(angle)
            const y = 215 + 160 * Math.sin(angle)
            const u = UNIVERSITY_BY_ID[edge.id]
            const active = partner === edge.id
            return <g key={edge.id} role="button" tabIndex={0} aria-label={u.name + ', ' + edge.shared + ' shared works'}
              aria-pressed={active} className="cursor-pointer" onClick={() => selectPartner(edge.id)}
              onKeyDown={(event) => { if (event.key === 'Enter' || event.key === ' ') { event.preventDefault(); selectPartner(edge.id) } }}>
              <line x1={360} y1={215} x2={x} y2={y} stroke={active ? 'var(--gold)' : 'var(--primary)'}
                strokeOpacity={active ? 0.95 : 0.4} strokeWidth={1 + 5 * edge.shared / graph[0].shared} />
              <circle cx={x} cy={y} r={active ? 11 : 8} fill={CLASS_COLORS[u.classification]} />
              <text x={x} y={y + (y > 215 ? 24 : -14)} textAnchor="middle" className="fill-foreground text-[10px]">
                {u.name.length > 32 ? u.name.slice(0, 30) + '…' : u.name}
              </text>
            </g>
          })}
          <circle cx={360} cy={215} r={17} fill="var(--gold)" />
          <text x={360} y={247} textAnchor="middle" className="fill-foreground text-xs">{UNIVERSITY_BY_ID[focus]?.name}</text>
        </svg>
      </Panel>
      <Panel title="Shared publications" provenance="verified"
        actions={selected && <label className="text-xs">Topic{' '}
          <select value={topic} onChange={(event) => { setTopic(event.target.value); resetRecords() }}
            className="rounded border border-border bg-background p-1"><option value="">All topics</option>
            {topics.map((item) => <option key={item.id}>{item.name}</option>)}
          </select>
        </label>}>
        {!selected ? <p className="text-sm text-muted-foreground">Select a connection to list its publications.</p> :
          error ? <p role="alert">{error}</p> : !results ? <p role="status">Reading publication records…</p> : <>
            <p className="text-sm" aria-live="polite">{fmt(results.total)} distinct works</p>
            <ul className="mt-2 divide-y divide-border">{results.items.map((work) => (
              <li className="py-2" key={work.work_id}>
                <Link className="block text-sm text-primary hover:underline" href={'/research-dna/?id=' + work.work_id}>{work.title}</Link>
                <span className="text-xs text-muted-foreground">{work.publication_date} · {work.doi || work.work_id}</span>
              </li>
            ))}</ul>
            <div className="mt-3 flex items-center gap-3 text-sm">
              <button type="button" disabled={page <= 1} onClick={() => { setResults(undefined); setPage(page - 1) }}>Previous</button>
              <span>Page {page} of {Math.max(1, Math.ceil(results.total / 20))}</span>
              <button type="button" disabled={page * 20 >= results.total} onClick={() => { setResults(undefined); setPage(page + 1) }}>Next</button>
            </div>
          </>}
      </Panel>
    </SplitWorkspace>
  )
}

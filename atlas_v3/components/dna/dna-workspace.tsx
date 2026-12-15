'use client'

import { useEffect, useState } from 'react'
import { BookOpen, Database, Fingerprint, Globe2, Layers3, Network } from 'lucide-react'
import { api } from '@/lib/data/api'
import { release } from '@/lib/data/adapter'
import type { RecordTrace } from '@/lib/data/types'
import { Panel } from '@/components/kit/panel'
import { PageIntro, SplitWorkspace, KeyValue } from '@/components/kit/workspace'

const layers = [
  { name: 'Metadata', source: 'works.csv', icon: BookOpen },
  { name: 'Abstract', source: 'works.csv · abstract', icon: Layers3 },
  { name: 'Affiliations', source: 'work_university.csv', icon: Network },
  { name: 'Countries and topics', source: 'work_country.csv · work_topic.csv', icon: Globe2 },
  { name: 'Field provenance', source: 'works.csv · field_sources', icon: Fingerprint },
  { name: 'Raw lineage', source: 'row_lineage.csv · row_change_log.csv', icon: Database },
] as const

export function DnaWorkspace() {
  const [id, setId] = useState<string>(Object.values(release.examples)[0])
  const [selected, setSelected] = useState(0)
  const [exploded, setExploded] = useState(true)
  const [trace, setTrace] = useState<RecordTrace>()
  const [error, setError] = useState('')

  useEffect(() => {
    const params = new URLSearchParams(window.location.search)
    const requested = params.get('id')
    if (requested) setId(requested)
    if (params.get('view') === 'lineage') setSelected(layers.length - 1)
  }, [])

  useEffect(() => {
    const controller = new AbortController()
    api<RecordTrace>('trace', { id }, controller.signal).then(setTrace, (reason: Error) => {
      if (!controller.signal.aborted) setError(reason.message)
    })
    return () => controller.abort()
  }, [id])

  const work = trace?.publication.work_id === id ? trace.publication : undefined
  const fields = Object.entries(work?.field_sources ?? {})
  const active = layers[selected]
  const contents = [
    work?.date_precision ? 'Date precision · ' + work.date_precision : 'Saved publication fields',
    work ? (work.abstract ? 'Saved abstract available' : 'No saved abstract') : 'Abstract availability',
    work ? work.universities.length + ' linked universities' : 'Saved university links',
    work ? work.countries.length + ' partner codes · ' + work.keyword_topics.length + ' topic tags' : 'Saved country and topic links',
    work ? fields.length + ' recorded field decisions' : 'Recorded field decisions',
    work && trace ? trace.records.length + ' source records' : 'Recorded source references',
  ]

  return (
    <SplitWorkspace inspectorTitle="Selected layer" inspector={
      <div className="space-y-4">
        <h3 className="text-base font-semibold">{active.name}</h3>
        <p className="break-words font-mono text-sm text-primary">{active.source}</p>
        <KeyValue k="Record" v={<span className="break-all">{id}</span>} />
        <KeyValue k="Saved evidence" v={contents[selected]} />
      </div>
    }>
      <PageIntro eyebrow="Research DNA" title="Anatomy of a publication record"
        description="Separate the record into layers. Select a layer to inspect its saved values, field decisions, or raw-file lineage." />
      <div className="flex flex-wrap gap-2" aria-label="Prepared publication records">
        {Object.entries(release.examples).map(([label, key]) => (
          <button type="button" key={key} aria-pressed={id === key} onClick={() => { setError(''); setId(key) }}
            className="rounded border border-border px-3 py-2 text-sm aria-pressed:border-primary aria-pressed:text-primary">{label}</button>
        ))}
      </div>
      <Panel title="Exploded record layers" eyebrow={id}
        actions={<button type="button" onClick={() => setExploded(!exploded)} aria-expanded={exploded}
          className="rounded border border-border px-3 py-2 text-sm">{exploded ? 'Stack layers' : 'Explode layers'}</button>}>
        <ol className={exploded ? 'flex flex-col gap-2 border-l-2 border-primary/40 pl-2' : 'flex flex-col gap-0.5'}>
          {layers.map(({ name, icon: Icon }, index) => (
            <li key={name} className="flex transition-[padding] motion-reduce:transition-none"
              style={{ paddingInlineStart: exploded ? `clamp(0px, ${index * 1.7}vw, ${index * 15}px)` : 0 }}>
              <button type="button" aria-label={name} aria-pressed={selected === index} onClick={() => setSelected(index)}
                className="flex w-full min-w-0 flex-wrap items-center gap-x-3 gap-y-1 rounded border border-border bg-secondary/50 px-3 py-2.5 text-left hover:border-primary/60 aria-pressed:border-primary aria-pressed:bg-primary/15">
                <Icon className="size-5 shrink-0 text-primary" aria-hidden />
                <span className="text-sm font-semibold">{name}</span>
                <span className="text-sm text-muted-foreground">{contents[index]}</span>
              </button>
            </li>
          ))}
        </ol>
      </Panel>
      <Panel eyebrow={active.name} title={work?.title ?? 'Saved record'} provenance="verified">
        {error ? <p role="alert">{error}</p> : !work || !trace ? <p role="status">Reading the saved record and lineage…</p> :
          <div className="space-y-3 text-sm">
            {selected === 0 && <>
              <KeyValue k="Work ID" v={work.work_id} />
              <KeyValue k="DOI" v={work.doi || 'Unavailable'} />
              <KeyValue k="Publication date" v={work.publication_date || 'Unavailable'} />
              <KeyValue k="Date precision" v={work.date_precision || 'Unavailable'} />
              <KeyValue k="Source presence" v={work.source_presence.replaceAll('_', ' ')} />
              <KeyValue k="Citations at retrieval" v={work.citation_count ?? 'Unavailable'} />
            </>}
            {selected === 1 && <p className="whitespace-pre-wrap leading-relaxed">{work.abstract || 'No abstract was saved for this publication.'}</p>}
            {selected === 2 && <ul className="space-y-2">{work.universities.map((u) => <li key={u.university_id}>{u.name_en} <span className="text-muted-foreground">({u.university_id})</span></li>)}</ul>}
            {selected === 3 && <>
              <KeyValue k="Partner codes" v={work.countries.join(', ') || 'None recorded'} />
              <KeyValue k="Keyword tags" v={work.keyword_topics.join(', ') || 'None recorded'} />
            </>}
            {selected === 4 && <>
              <dl className="grid gap-2">{fields.map(([field, source]) => (
                <div key={field} className="grid grid-cols-2 gap-3 border-b border-border py-1">
                  <dt>{field.replaceAll('_', ' ')}</dt><dd className="break-words text-primary">{String(source)}</dd>
                </div>
              ))}</dl>
              {fields.length === 0 && <p>No field-source decisions were saved.</p>}
              <details><summary className="cursor-pointer text-primary">Saved source references</summary><EvidenceJson value={work.source_refs} /></details>
            </>}
            {selected === 5 && <>
              {trace.status && <p>{trace.status}</p>}
              {trace.records.map((row) => (
                <details className="rounded border border-border p-3" key={row.raw_ref}>
                  <summary className="cursor-pointer break-all font-semibold">{row.source} · {row.source_id}</summary>
                  <p className="mt-2 break-all font-mono text-sm">Raw reference <span className="text-primary">{row.raw_ref}</span></p>
                  <p className="mt-2">Saved fields · {row.field_names.join(', ') || 'None recorded'}</p>
                  {row.changes.length > 0 && <EvidenceJson value={row.changes} />}
                  {row.unavailable_changes.length > 0 && <p>Change details unavailable · {row.unavailable_changes.join(', ')}</p>}
                </details>
              ))}
            </>}
          </div>}
      </Panel>
    </SplitWorkspace>
  )
}

export function EvidenceJson({ value }: { value: unknown }) {
  return <pre className="max-h-96 overflow-auto whitespace-pre-wrap break-all rounded border border-border bg-background p-3 text-sm">{JSON.stringify(value, null, 2)}</pre>
}

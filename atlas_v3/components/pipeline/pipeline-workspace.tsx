'use client'

import Link from 'next/link'
import { useState } from 'react'
import { release } from '@/lib/data/adapter'
import { CrossrefCounts } from '@/components/kit/crossref-counts'
import { Panel } from '@/components/kit/panel'
import { KeyValue, PageIntro, SplitWorkspace } from '@/components/kit/workspace'
import { fmt } from '@/lib/format'
import { SourceSankey } from './source-sankey'

const stages = [
  { name: 'Raw source', explanation: 'The manifest records saved payloads and their SHA-256 hashes.', code: 'src/files.py', rows: ['raw'] },
  { name: 'Extraction', explanation: 'Extracted records are reconciled against the saved input counts.', code: 'src/collect.py', rows: ['extract'] },
  { name: 'Cleaning and matching', explanation: 'Source rows are normalized and university identities are resolved. The saved reconciliation records accepted and rejected rows.', code: 'src/cleaning.py', rows: ['clean', 'scope', 'match', 'reject_log'] },
  { name: 'Text and dates', explanation: 'The saved release retains date precision and reconstructs available abstracts.', code: 'src/dates.py · src/abstract_rebuilder.py', rows: ['dates'] },
  { name: 'Integration', explanation: 'Normalized DOI joins eligible source rows. Matched pairs become one final work with saved provenance.', code: 'src/integration.py', rows: ['integrate'] },
  { name: 'Transformation', explanation: 'Separate tidy tables preserve many-to-many relationships without duplicating works.', code: 'src/transformation.py', rows: [] },
  { name: 'Validation', explanation: 'The validation report records the results of the release checks.', code: 'src/validation.py', rows: [] },
  { name: 'Publishing', explanation: 'The final release records the work and dataset totals, accompanied by a machine-readable dictionary.', code: 'src/publishing.py', rows: ['final'] },
]

export function PipelineWorkspace() {
  const [index, setIndex] = useState(0)
  const stage = stages[index]
  const counts = release.reconciliation.filter((row) => stage.rows.includes(row.stage))
  const summary = release.summary
  return (
    <SplitWorkspace inspectorTitle={`Stage ${index + 1} of ${stages.length}`} inspector={<div className="space-y-3">
      <h3 className="text-sm font-semibold">{stage.name}</h3>
      <p className="text-sm text-muted-foreground">{stage.explanation}</p>
      <KeyValue k="Implementation" v={stage.code} />
      <Link href="/simulator/" className="text-sm text-primary underline">Open the Python demonstrations</Link>
    </div>}>
      <PageIntro eyebrow="Data engineering workflow"
        title={`From ${fmt(summary.rawFiles)} raw files to ${summary.finalDatasets} validated datasets`}
        description="Select any stage to review its saved counts and evidence."
        actions={<>
          <button className="rounded border border-border px-3 py-1" type="button" disabled={index === 0} onClick={() => setIndex(index - 1)}>Previous stage</button>
          <button className="rounded border border-border px-3 py-1" type="button" disabled={index === stages.length - 1} onClick={() => setIndex(index + 1)}>Next stage</button>
        </>} />
      <Panel title="Source systems" provenance="verified">
        <div className="grid grid-cols-2 gap-3 md:grid-cols-3">{release.rawFiles.map((source) => (
          <KeyValue key={source.source} k={source.source === '_runs' ? 'Run metadata' : source.source} v={fmt(source.files) + ' files'} />
        ))}</div>
      </Panel>
      <Panel title="Eight stages" bodyClassName="p-0">
        <ol className="grid grid-cols-2 md:grid-cols-4">{stages.map((item, i) => (
          <li key={item.name}>
            <button type="button" aria-current={index === i ? 'step' : undefined} onClick={() => setIndex(i)}
              className="flex h-full w-full items-center gap-2 border-b border-r border-border p-3 text-left text-sm aria-[current=step]:bg-primary/15 aria-[current=step]:text-primary">
              <span className="rounded-full border border-current px-2 text-xs">{i + 1}</span>{item.name}
            </button>
          </li>
        ))}</ol>
      </Panel>
      <Panel title={stage.name} provenance="verified">
        <p className="mb-3 text-sm text-muted-foreground">{stage.explanation}</p>
        <div className="space-y-2" aria-live="polite">
          {counts.map((row) => <KeyValue key={row.dataset + row.stage + row.metric}
            k={row.dataset + ' · ' + row.stage + ' · ' + row.metric.replaceAll('_', ' ')} v={fmt(Number(row.count))} />)}
          {index === 5 && <KeyValue k="Work–university relationships" v={fmt(summary.workUniversityLinks)} />}
          {index === 6 && <KeyValue k="Passing release checks" v={fmt(summary.validationChecksPassed)} />}
          {index === 7 && <KeyValue k="Final datasets" v={fmt(summary.finalDatasets)} />}
        </div>
        {index === 2 && <ul className="mt-4 space-y-2">{release.changes.map((row) => (
          <li key={row.rule} className="rounded border border-border p-2 text-xs">
            <strong>{row.rule}</strong><br />{row.before_example || 'Unavailable'} → {row.after_example || 'Unavailable'}
          </li>
        ))}</ul>}
      </Panel>
      <Panel title="Crossref records from acquisition to DOI integration" provenance="verified">
        <CrossrefCounts />
        <p className="mt-3 text-sm text-muted-foreground">Cleaning rejects are counted before the DOI join. The overlaps are accepted Crossref records that match a work in OpenAlex.</p>
      </Panel>
      <SourceSankey />
    </SplitWorkspace>
  )
}

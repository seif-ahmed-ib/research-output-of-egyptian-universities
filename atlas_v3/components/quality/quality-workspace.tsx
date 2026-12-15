'use client'

import Link from 'next/link'
import { useState, type FormEvent } from 'react'
import { atlas, release } from '@/lib/data/adapter'
import { api } from '@/lib/data/api'
import { fmt } from '@/lib/format'
import { Panel } from '@/components/kit/panel'
import { PageIntro, SplitWorkspace, KeyValue } from '@/components/kit/workspace'

export function QualityWorkspace() {
  const { data: checks } = atlas.validationChecks()
  const [selected, setSelected] = useState(checks[0])
  const [query, setQuery] = useState('')
  const [message, setMessage] = useState('')
  const [match, setMatch] = useState('')
  const [loading, setLoading] = useState(false)

  async function trace(event: FormEvent) {
    event.preventDefault()
    setMatch('')
    const value = query.trim()
    if (!value) {
      setMessage('Enter a Work ID or DOI, or choose a prepared record below.')
      return
    }
    setLoading(true)
    setMessage('')
    try {
      const result = await api<{id: string}>('locate', { q: value })
      setMatch(result.id)
    } catch (error) {
      setMessage(error instanceof Error ? error.message : 'Record lookup failed.')
    } finally {
      setLoading(false)
    }
  }

  return (
    <SplitWorkspace inspectorTitle="Validation detail" inspector={<div className="space-y-3">
      <h3 className="break-words text-sm font-semibold">{selected.name}</h3>
      <p className="text-sm text-muted-foreground">{selected.rule}</p>
      <KeyValue k="Severity" v={selected.severity} />
      <KeyValue k="Failing rows" v={selected.failing_rows} />
    </div>}>
      <PageIntro eyebrow="Release audit" title="Quality & Evidence" description="Read saved validation results, trace a publication, and inspect the official academic figures." />
      <Panel title={fmt(release.summary.validationChecksPassed) + ' passing validation checks'} provenance="verified">
        <ul className="grid gap-1 md:grid-cols-2">{checks.map((check) => (
          <li key={check.id}><button type="button" aria-pressed={selected.id === check.id} onClick={() => setSelected(check)}
            className="w-full break-words rounded border border-border p-2 text-left text-xs aria-pressed:border-primary">
            {check.passed ? 'Pass' : 'Fail'} · {check.name.replaceAll('_', ' ')}
          </button></li>
        ))}</ul>
      </Panel>
      <Panel title="Record tracer" provenance="verified">
        <form onSubmit={trace} className="flex flex-wrap gap-2">
          <label className="flex items-center gap-2 text-sm">Work ID or DOI
            <input value={query} onChange={(event) => { setQuery(event.target.value); setMatch(''); setMessage('') }}
              className="min-w-0 rounded border border-border bg-background px-2 py-1" />
          </label>
          <button type="submit" disabled={loading} className="rounded bg-primary px-3 py-1 text-sm text-primary-foreground">Trace</button>
        </form>
        {message && <p role="alert" className="mt-2 text-sm">{message}</p>}
        {match && <Link className="mt-2 block text-primary" href={'/research-dna/?id=' + match}>Open lineage for {match}</Link>}
        <ul className="mt-3 flex flex-wrap gap-3">{Object.entries(release.examples).map(([label, id]) => (
          <li key={id}><Link href={'/research-dna/?id=' + id} className="text-sm text-primary underline">{label}</Link></li>
        ))}</ul>
      </Panel>
      <div id="academic-evidence">
        <Panel title="Original Atlas 2.0 academic evidence" provenance="verified">
          <ul className="grid gap-3 text-sm md:grid-cols-2">
            <li><a href="/academic/FINAL_COMPLIANCE_AUDIT.md" className="text-primary underline">Academic compliance audit</a></li>
            <li><a href="/academic/REQUIREMENTS_TRACEABILITY_MATRIX.csv" className="text-primary underline">Academic compliance register and requirement-to-file mapping (CSV)</a></li>
            <li><a href="/academic/PROJECT_23_COVER_SHEET.pdf" className="text-primary underline">Original Project 23 cover sheet (PDF)</a></li>
            <li><a href="/academic/FINAL_SUBMISSION_CHECKLIST.md" className="text-primary underline">Original submission checklist</a></li>
            <li><a href="/academic/data_quality_report.md" className="text-primary underline">Data profiling and quality report</a></li>
            <li><a href="/academic/source_evaluation.md" className="text-primary underline">Source evaluation report</a></li>
          </ul>
          <p className="mt-3 text-sm text-muted-foreground">The original audit records which academic and administrative evidence is incomplete.</p>
        </Panel>
      </div>
      <div id="original-figures">
      <Panel title="Seven original research figures" provenance="verified">
        <ul className="grid gap-3 md:grid-cols-2">{release.figures.map((figure) => (
          <li className="min-w-0 rounded border border-border p-3" key={figure.name}>
            <a href={figure.url} className="text-sm text-primary underline">{figure.title.replace('�', '–')}</a>
            <p className="mt-1 text-xs text-muted-foreground">{figure.finding}</p>
            <p className="mt-1 text-xs text-muted-foreground">{figure.inputs}</p>
          </li>
        ))}</ul>
      </Panel>
      </div>
      <Panel title="Final datasets" provenance="verified">
        <ul className="space-y-1">{release.datasets.map((file) => <li key={file.name}><KeyValue k={file.name} v={fmt(file.rows)} /></li>)}</ul>
      </Panel>
    </SplitWorkspace>
  )
}

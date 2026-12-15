'use client'

import { useEffect, useState } from 'react'
import { PageIntro, SplitWorkspace } from '@/components/kit/workspace'
import { Panel } from '@/components/kit/panel'
import { api } from '@/lib/data/api'
import { ComparisonTable } from './comparison-table'

type LabResult = {
  title: string
  label: string
  input: unknown
  result: unknown
  excerpt: {file: string; function: string; lines: string[]}
}

const examplesDescription: Record<string, string> = {
  dates: 'Python preserves the supplied date precision. A month-precision input keeps its year and month without inventing a day.',
  doi: 'The DOI resolver prefix is stripped and the identifier is normalized before a join.',
  integration: 'The teaching join shows how normalized DOI keys are reconciled. The release rows below report the observed source-presence counts.',
  hash: 'Python reads a registered local file and compares its SHA-256 digest with the saved manifest.',
  duplicates: 'The example compares source rows with the same identifier. The result shows the survivor and the saved reference behavior.',
  missing: 'The teaching example converts cells to numbers where possible and represents unparseable inputs as missing.',
  matching: 'The example runs the existing matcher against saved ROR rows and displays the configured thresholds and any saved decision.',
  balance: 'A zero saved balance indicates that the reported counts reconcile for that check.',
  abstract: 'The Python function reconstructs text from the ordered positions in the inverted index.',
}

const presets = [
  { label: 'Month precision', key: 'dates' },
  { label: 'DOI cleanup', key: 'doi' },
  { label: 'DOI join and release counts', key: 'integration' },
  { label: 'Verify a saved raw-file hash', key: 'hash' },
]

export function SimulatorWorkspace() {
  const [examples, setExamples] = useState<Record<string, [string, string]>>({})
  const [key, setKey] = useState('dates')
  const [input, setInput] = useState('')
  const [result, setResult] = useState<LabResult>()
  const [error, setError] = useState('')
  const [running, setRunning] = useState(false)

  useEffect(() => {
    const controller = new AbortController()
    api<{ examples: typeof examples }>('demo', {}, controller.signal).then((response) => {
      const requested = new URLSearchParams(window.location.search).get('example')
      const preset = presets.find((item) => item.key === requested)
      const initial = preset?.key ?? 'dates'
      setExamples(response.examples)
      setKey(initial)
      setInput(response.examples[initial][1])
      if (preset) void run(initial, response.examples[initial][1], controller.signal)
    }, (reason: Error) => { if (!controller.signal.aborted) setError(reason.message) })
    return () => controller.abort()
  }, [])

  async function run(operation: string, value: string, signal?: AbortSignal) {
    setRunning(true)
    setError('')
    setResult(undefined)
    try {
      setResult(await api<LabResult>('demo', { key: operation, input: value.replace(/[\r\n\t]/g, ' ') }, signal))
    } catch (reason) {
      if (!signal?.aborted) setError(reason instanceof Error ? reason.message : 'The operation failed.')
    } finally {
      if (!signal?.aborted) setRunning(false)
    }
  }

  function prepare(operation: string) {
    const [, value] = examples[operation]
    setKey(operation)
    setInput(value)
    void run(operation, value)
  }

  return (
    <SplitWorkspace inspectorTitle="Python implementation" inspector={result ? (
      <details>
        <summary className="cursor-pointer break-words text-sm text-primary">{result.excerpt.file} · {result.excerpt.function}</summary>
        <pre className="mt-3 whitespace-pre-wrap break-all text-sm">{result.excerpt.lines.join('')}</pre>
      </details>
    ) : <p className="text-sm text-muted-foreground">Run a prepared operation to inspect its implementation and evidence.</p>}>
      <PageIntro eyebrow="What-if simulator" title="Wrangling laboratory"
        description="Run the saved Python operations on prepared inputs. Results identify educational examples and evidence from the verified release." />
      <Panel title="Prepared operations">
        <div className="flex flex-col gap-3">
          <div className="flex flex-wrap gap-2" role="group" aria-label="One-click examples">
            {presets.map((item) => <button type="button" key={item.key} disabled={running || !examples[item.key]}
              className="rounded border border-primary/60 px-3 py-2 text-sm text-primary hover:bg-primary/15"
              onClick={() => prepare(item.key)}>{item.label}</button>)}
          </div>
          <label className="flex flex-wrap items-center gap-2 text-sm">Operation
            <select value={key} disabled={running} onChange={(event) => {
              setKey(event.target.value)
              setInput(examples[event.target.value][1])
              setResult(undefined)
              setError('')
            }} className="max-w-full rounded border border-border bg-background p-2">
              {Object.entries(examples).map(([id, [title]]) => <option key={id} value={id}>{title}</option>)}
            </select>
          </label>
          <label className="flex flex-col gap-1 text-sm">Input
            <textarea value={input} disabled={running} maxLength={1100} onChange={(event) => setInput(event.target.value)}
              className="min-h-16 rounded border border-border bg-background p-2 font-mono text-sm" />
          </label>
          <div className="flex flex-wrap gap-2">
            <button type="button" disabled={running || !examples[key]} onClick={() => prepare(key)}
              className="rounded bg-primary px-3 py-2 text-sm text-primary-foreground">Run prepared example</button>
            <button type="button" disabled={running || !examples[key]} onClick={() => void run(key, input)}
              className="rounded border border-border px-3 py-2 text-sm">Run current input</button>
          </div>
          {running && <p role="status">Running Python operation…</p>}
          {error && <p role="alert">{error}</p>}
        </div>
      </Panel>
      {result && <Panel title={result.title} eyebrow={result.label}>
        <p className="mb-3 text-sm leading-relaxed text-muted-foreground">{examplesDescription[key] ?? 'The table shows the input and the values returned by the operation. Highlighted cells identify changed or newly produced values.'}</p>
        <ComparisonTable operation={key} before={result.input} after={result.result} />
      </Panel>}
    </SplitWorkspace>
  )
}


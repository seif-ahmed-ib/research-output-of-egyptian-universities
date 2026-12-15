'use client'

import Link from 'next/link'
import { useState } from 'react'
import { ArrowRight, Check } from 'lucide-react'
import { Panel } from '@/components/kit/panel'
import { atlas } from '@/lib/data/adapter'

export function ValidationSummary({ className }: { className?: string }) {
  const s = atlas.summary().data
  const checks = atlas.validationChecks().data
  const [hover, setHover] = useState<number | null>(null)
  const current = checks.find((c) => c.id === hover)

  return (
    <Panel
      className={className}
      eyebrow="Validation summary"
      title={`${s.validationChecksPassed} / ${checks.length} checks passed`}
      provenance="verified"
      actions={
        <Link href="/quality" className="inline-flex items-center gap-1 text-xs text-primary hover:underline">
          Evidence <ArrowRight className="size-3" />
        </Link>
      }
    >
      <div className="flex h-full flex-col gap-4">
        <div className="grid grid-cols-8 gap-1.5" role="group" aria-label="Validation checks">
          {checks.map((c) => (
            <button
              key={c.id}
              type="button"
              onMouseEnter={() => setHover(c.id)}
              onFocus={() => setHover(c.id)}
              onClick={() => setHover(c.id)}
              onMouseLeave={() => setHover(null)}
              aria-label={`Check ${c.id}: ${c.name} — passed`}
              className="flex aspect-square items-center justify-center rounded border border-primary/25 bg-primary/10 text-primary transition-colors hover:bg-primary/25"
            >
              <Check className="size-3" />
            </button>
          ))}
        </div>
        <div className="min-h-14 rounded-md border border-border bg-background/50 p-3 text-xs">
          {current ? (
            <div className="flex flex-col gap-1">
              <span className="font-mono text-[10px] uppercase tracking-wider text-muted-foreground">
                #{current.id} · {current.severity}
              </span>
              <span className="text-foreground">{current.name}</span>
            </div>
          ) : (
            <span className="text-muted-foreground">Focus or select a cell to read the saved check.</span>
          )}
        </div>
        <div className="mt-auto grid grid-cols-2 gap-3 text-xs">
          <div className="flex flex-col gap-0.5">
            <span className="text-muted-foreground">Registered raw files</span>
            <span className="tabular font-mono text-lg text-foreground">{s.rawFiles}</span>
          </div>
          <div className="flex flex-col gap-0.5">
            <span className="text-muted-foreground">Final datasets</span>
            <span className="tabular font-mono text-lg text-foreground">{s.finalDatasets}</span>
          </div>
        </div>
      </div>
    </Panel>
  )
}

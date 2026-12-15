'use client'

import { useState } from 'react'
import Link from 'next/link'
import { ArrowRight, Workflow } from 'lucide-react'
import { PageIntro, SplitWorkspace } from '@/components/kit/workspace'
import { HeadlineMetrics } from './headline-metrics'
import { SourceIntegration } from './source-integration'
import { MonthlyChart } from './monthly-chart'
import { UniversityRankings } from './university-rankings'
import { TopicDistribution } from './topic-distribution'
import { InternationalPanel } from './international-panel'
import { ValidationSummary } from './validation-summary'
import { UniversityInspector } from './university-inspector'
import { atlas } from '@/lib/data/adapter'

export function OverviewWorkspace() {
  const universities = atlas.universities().data
  const [selectedId, setSelectedId] = useState<string>(universities[0].id)
  const [topic, setTopic] = useState<string | null>(null)
  const selected = universities.find((u) => u.id === selectedId) ?? universities[0]

  return (
    <SplitWorkspace inspectorTitle="University inspector" inspector={<UniversityInspector university={selected} />}>
      <PageIntro
        eyebrow={`Research period ${atlas.summary().data.researchPeriod}`}
        title="Egyptian university research, measured end to end"
        description="A single evidence-backed view of publication output, institutional performance and international reach — every figure traceable to the wrangling pipeline that produced it."
        actions={
          <>
            <Link
              href="/pipeline"
              className="inline-flex h-9 items-center gap-2 rounded-md bg-primary px-3.5 text-sm font-medium text-primary-foreground transition-opacity hover:opacity-90"
            >
              <Workflow className="size-4" />
              Trace the pipeline
            </Link>
            <Link
              href="/digital-twin"
              className="inline-flex h-9 items-center gap-2 rounded-md border border-border px-3.5 text-sm font-medium text-foreground transition-colors hover:bg-secondary"
            >
              Enter digital twin
              <ArrowRight className="size-4" />
            </Link>
          </>
        }
      />
      <HeadlineMetrics />
      <SourceIntegration />
      <div className="grid gap-5 xl:grid-cols-5">
        <MonthlyChart className="xl:col-span-3" />
        <ValidationSummary className="xl:col-span-2" />
      </div>
      <div className="grid gap-5 xl:grid-cols-2">
        <UniversityRankings selectedId={selectedId} onSelect={setSelectedId} topic={topic} />
        <TopicDistribution active={topic} onSelect={(next) => {
          setTopic(next)
          if (next && !(selected.topicCounts[next] ?? 0)) {
            const first = universities.find((u) => (u.topicCounts[next] ?? 0) > 0)
            if (first) setSelectedId(first.id)
          }
        }} />
      </div>
      <InternationalPanel />
    </SplitWorkspace>
  )
}

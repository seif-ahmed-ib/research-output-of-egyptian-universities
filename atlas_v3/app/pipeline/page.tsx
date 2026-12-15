import type { Metadata } from 'next'
import { PipelineWorkspace } from '@/components/pipeline/pipeline-workspace'

export const metadata: Metadata = { title: 'Data Pipeline — Egyptian Research Atlas' }

export default function Page() {
  return <PipelineWorkspace />
}

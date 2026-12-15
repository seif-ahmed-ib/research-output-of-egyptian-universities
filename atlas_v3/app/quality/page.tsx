import type { Metadata } from 'next'
import { QualityWorkspace } from '@/components/quality/quality-workspace'

export const metadata: Metadata = { title: 'Quality & Evidence — Egyptian Research Atlas' }

export default function Page() {
  return <QualityWorkspace />
}

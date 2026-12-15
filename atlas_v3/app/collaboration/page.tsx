import type { Metadata } from 'next'
import { CollaborationWorkspace } from '@/components/collaboration/collaboration-workspace'

export const metadata: Metadata = { title: 'Collaboration Intelligence — Egyptian Research Atlas' }

export default function Page() {
  return <CollaborationWorkspace />
}

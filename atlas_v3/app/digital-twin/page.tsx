import type { Metadata } from 'next'
import { TwinWorkspace } from '@/components/twin/twin-workspace'

export const metadata: Metadata = { title: 'University Digital Twin — Egyptian Research Atlas' }

export default function Page() {
  return <TwinWorkspace />
}

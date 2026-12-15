import type { Metadata } from 'next'
import { DnaWorkspace } from '@/components/dna/dna-workspace'

export const metadata: Metadata = { title: 'Research DNA — Egyptian Research Atlas' }

export default function Page() {
  return <DnaWorkspace />
}

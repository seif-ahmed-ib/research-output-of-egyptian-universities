import type { Metadata } from 'next'
import { SimulatorWorkspace } from '@/components/simulator/simulator-workspace'

export const metadata: Metadata = { title: 'Wrangling Simulator — Egyptian Research Atlas' }

export default function Page() {
  return <SimulatorWorkspace />
}

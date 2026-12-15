import type { Metadata } from 'next'
import { DefenseMode } from '@/components/defense/defense-mode'

export const metadata: Metadata = { title: 'Guided Defense — Egyptian Research Atlas' }

export default function Page() {
  return <DefenseMode />
}

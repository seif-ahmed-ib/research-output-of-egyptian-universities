import {
  Building2,
  Dna,
  FlaskConical,
  LayoutDashboard,
  Network,
  Presentation,
  ShieldCheck,
  Workflow,
  type LucideIcon,
} from 'lucide-react'

export interface NavItem {
  href: string
  label: string
  short: string
  icon: LucideIcon
  description: string
}

export const NAV_ITEMS: NavItem[] = [
  { href: '/', label: 'Research Overview', short: 'Overview', icon: LayoutDashboard, description: 'Publication statistics, rankings, topics and integration' },
  { href: '/pipeline', label: 'Data Pipeline', short: 'Pipeline', icon: Workflow, description: 'Interactive data engineering workflow' },
  { href: '/digital-twin', label: 'University Digital Twin', short: 'Digital Twin', icon: Building2, description: '3D research city of Egyptian universities' },
  { href: '/collaboration', label: 'Collaboration Intelligence', short: 'Collaboration', icon: Network, description: 'Institutional co-authorship network' },
  { href: '/simulator', label: 'Wrangling Simulator', short: 'Simulator', icon: FlaskConical, description: 'What-if data wrangling laboratory' },
  { href: '/research-dna', label: 'Research DNA', short: 'Research DNA', icon: Dna, description: 'Exploded anatomy of a publication record' },
  { href: '/quality', label: 'Quality & Evidence', short: 'Quality', icon: ShieldCheck, description: 'Validation, integrity and record tracing' },
]

export const DEFENSE_ITEM: NavItem = {
  href: '/defense',
  label: 'Guided Defense Mode',
  short: 'Defense',
  icon: Presentation,
  description: 'Fullscreen guided presentation',
}

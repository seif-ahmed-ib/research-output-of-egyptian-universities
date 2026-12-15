'use client'

import { usePathname } from 'next/navigation'
import { NAV_ITEMS } from './nav'
import { VERIFIED_SUMMARY } from '@/lib/data/verified'

export function Topbar() {
  const pathname = usePathname()
  const current =
    NAV_ITEMS.find((i) => (i.href === '/' ? pathname === '/' : pathname.startsWith(i.href))) ?? NAV_ITEMS[0]

  return (
    <header className="flex h-14 shrink-0 items-center justify-between gap-4 border-b border-border bg-surface/60 px-6 backdrop-blur">
      <div className="flex min-w-0 items-center gap-3">
        <span className="font-mono text-[11px] uppercase tracking-widest text-muted-foreground">Atlas</span>
        <span className="text-muted-foreground/40" aria-hidden>
          /
        </span>
        <h1 className="truncate text-sm font-medium text-foreground">{current.label}</h1>
        <span className="hidden truncate text-xs text-muted-foreground lg:inline">— {current.description}</span>
      </div>
      <div className="flex shrink-0 items-center gap-4 text-xs">
        <span className="hidden items-center gap-2 text-muted-foreground md:flex">
          <span className="font-mono uppercase tracking-wider">Period</span>
          <span className="rounded border border-border px-1.5 py-0.5 font-mono text-foreground">{VERIFIED_SUMMARY.researchPeriod}</span>
        </span>
        <span className="flex items-center gap-3 rounded-md border border-border px-2.5 py-1">
          <span className="flex items-center gap-1.5">
            <span className="size-1.5 rounded-full bg-primary" aria-hidden />
            <span className="text-muted-foreground">Verified</span>
          </span>
          <span className="flex items-center gap-1.5">
            <span className="size-1.5 rounded-full bg-gold" aria-hidden />
            <span className="text-muted-foreground">Educational examples</span>
          </span>
        </span>
      </div>
    </header>
  )
}

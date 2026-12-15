'use client'

import { useState } from 'react'
import { PanelRightClose, PanelRightOpen } from 'lucide-react'
import { cn } from '@/lib/utils'

export function PageIntro({
  eyebrow,
  title,
  description,
  actions,
}: {
  eyebrow: string
  title: string
  description: string
  actions?: React.ReactNode
}) {
  return (
    <div className="flex flex-wrap items-end justify-between gap-4">
      <div className="flex max-w-2xl flex-col gap-1.5">
        <span className="font-mono text-[11px] uppercase tracking-widest text-gold">{eyebrow}</span>
        <h2 className="text-balance text-2xl font-semibold tracking-tight text-foreground">{title}</h2>
        <p className="text-pretty text-sm leading-relaxed text-muted-foreground">{description}</p>
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
    </div>
  )
}

/** Main canvas with a collapsible contextual inspector on the right. */
export function SplitWorkspace({
  children,
  inspector,
  inspectorTitle = 'Inspector',
  className,
}: {
  children: React.ReactNode
  inspector: React.ReactNode
  inspectorTitle?: string
  className?: string
}) {
  const [open, setOpen] = useState(true)
  return (
    <div className={cn('flex min-h-full', className)}>
      <div className="flex min-w-0 flex-1 flex-col gap-5 p-6">{children}</div>
      <aside
        aria-label={inspectorTitle}
        className={cn(
          'sticky top-0 flex h-[calc(100dvh-3.5rem)] shrink-0 flex-col border-l border-border bg-surface/70 transition-[width] duration-300 ease-out',
          open ? 'w-80 xl:w-96' : 'w-11',
        )}
      >
        <div className={cn('flex h-11 shrink-0 items-center border-b border-border', open ? 'justify-between px-4' : 'justify-center')}>
          {open && <span className="font-mono text-[10px] uppercase tracking-widest text-muted-foreground">{inspectorTitle}</span>}
          <button
            type="button"
            onClick={() => setOpen((o) => !o)}
            aria-label={open ? 'Collapse inspector' : 'Expand inspector'}
            className="rounded p-1 text-muted-foreground transition-colors hover:bg-secondary hover:text-foreground"
          >
            {open ? <PanelRightClose className="size-4" /> : <PanelRightOpen className="size-4" />}
          </button>
        </div>
        {open && <div className="scrollbar-thin min-h-0 flex-1 overflow-y-auto p-4">{inspector}</div>}
      </aside>
    </div>
  )
}

export function InspectorSection({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <div className="flex flex-col gap-2 border-b border-border pb-4 last:border-0">
      <h3 className="font-mono text-[10px] uppercase tracking-widest text-muted-foreground">{title}</h3>
      {children}
    </div>
  )
}

export function KeyValue({ k, v, accent }: { k: string; v: React.ReactNode; accent?: boolean }) {
  return (
    <div className="flex items-baseline justify-between gap-3 text-sm">
      <span className="text-muted-foreground">{k}</span>
      <span className={cn('tabular text-right font-medium', accent ? 'text-primary' : 'text-foreground')}>{v}</span>
    </div>
  )
}

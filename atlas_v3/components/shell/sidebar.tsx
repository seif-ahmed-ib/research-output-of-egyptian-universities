'use client'

import Link from 'next/link'
import { usePathname } from 'next/navigation'
import { PanelLeftClose, PanelLeftOpen } from 'lucide-react'
import { cn } from '@/lib/utils'
import { DEFENSE_ITEM, NAV_ITEMS } from './nav'
import { AtlasMark } from './atlas-mark'

export function Sidebar({ collapsed, onToggle }: { collapsed: boolean; onToggle: () => void }) {
  const pathname = usePathname()

  return (
    <aside
      className={cn(
        'flex shrink-0 flex-col border-r border-sidebar-border bg-sidebar transition-[width] duration-300 ease-out',
        collapsed ? 'w-16' : 'w-60',
      )}
      aria-label="Primary"
    >
      <div className={cn('flex h-14 items-center gap-3 border-b border-sidebar-border', collapsed ? 'justify-center px-2' : 'px-4')}>
        <AtlasMark className="size-7 shrink-0" />
        {!collapsed && (
          <div className="flex min-w-0 flex-col leading-tight">
            <span className="truncate text-sm font-semibold text-foreground">Egyptian Research Atlas</span>
            <span className="truncate font-mono text-[10px] uppercase tracking-widest text-gold">Command Center</span>
          </div>
        )}
      </div>

      <nav className="flex flex-1 flex-col gap-1 p-2">
        {!collapsed && (
          <span className="px-2 pb-1 pt-2 font-mono text-[10px] uppercase tracking-widest text-muted-foreground">Workspaces</span>
        )}
        {NAV_ITEMS.map((item) => {
          const active = item.href === '/' ? pathname === '/' : pathname.startsWith(item.href)
          const Icon = item.icon
          return (
            <Link
              key={item.href}
              href={item.href}
              title={collapsed ? item.label : undefined}
              aria-current={active ? 'page' : undefined}
              className={cn(
                'group relative flex h-9 items-center gap-3 rounded-md text-sm transition-colors',
                collapsed ? 'justify-center' : 'px-3',
                active
                  ? 'bg-sidebar-accent text-foreground'
                  : 'text-sidebar-foreground/70 hover:bg-sidebar-accent/60 hover:text-foreground',
              )}
            >
              {active && <span className="absolute inset-y-2 left-0 w-0.5 rounded-full bg-primary" aria-hidden />}
              <Icon className={cn('size-4 shrink-0', active ? 'text-primary' : '')} />
              {!collapsed && <span className="truncate">{item.short}</span>}
              {collapsed && <span className="sr-only">{item.label}</span>}
            </Link>
          )
        })}
      </nav>

      <div className="flex flex-col gap-2 border-t border-sidebar-border p-2">
        <Link
          href={DEFENSE_ITEM.href}
          className={cn(
            'flex h-9 items-center gap-3 rounded-md border border-gold/30 bg-gold/10 text-sm font-medium text-gold transition-colors hover:bg-gold/20',
            collapsed ? 'justify-center' : 'px-3',
          )}
          title={collapsed ? DEFENSE_ITEM.label : undefined}
        >
          <DEFENSE_ITEM.icon className="size-4 shrink-0" />
          {!collapsed ? <span>Defense Mode</span> : <span className="sr-only">{DEFENSE_ITEM.label}</span>}
        </Link>
        <button
          type="button"
          onClick={onToggle}
          className={cn(
            'flex h-8 items-center gap-3 rounded-md text-xs text-muted-foreground transition-colors hover:bg-sidebar-accent hover:text-foreground',
            collapsed ? 'justify-center' : 'px-3',
          )}
          aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
        >
          {collapsed ? <PanelLeftOpen className="size-4" /> : <PanelLeftClose className="size-4" />}
          {!collapsed && <span>Collapse</span>}
        </button>
      </div>
    </aside>
  )
}

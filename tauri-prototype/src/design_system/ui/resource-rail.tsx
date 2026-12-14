// Adapted from the Panelo UI Resource Sidebar Row and Glyph (MIT).
// Copyright (c) 2026 Raycanvas. See ../../../licenses/panelo-ui.txt.
import type { ReactNode } from 'react'
import { cn } from '../cn.ts'
import { Button } from './button.tsx'

export function ResourceRail({ children }: { children: ReactNode }) {
  return <aside className="min-w-0 space-y-3 overflow-auto border-b border-border/60 bg-secondary/25 px-2.5 py-3 lg:border-e lg:border-b-0">
    {children}
  </aside>
}

export function ResourceRailGroup({ label, children }: { label: string; children: ReactNode }) {
  return <nav aria-label={label} className="space-y-1">
    <p className="truncate px-2 text-xs leading-5 font-medium text-muted-foreground">{label}</p>
    <ul className="flex flex-wrap gap-0.5 lg:grid">{children}</ul>
  </nav>
}

const rowClass =
  'flex h-8 min-w-0 cursor-pointer items-center justify-start gap-2 rounded-md px-2 text-start text-sm leading-5 font-medium text-foreground transition-colors hover:bg-foreground/[0.05] hover:text-foreground motion-reduce:transition-none lg:w-full'

export function ResourceRailChoice({ icon, label, current, onSelect }: {
  icon: ReactNode
  label: string
  current: boolean
  onSelect: () => void
}) {
  return <li className="min-w-0 max-w-full">
    <Button type="button" variant="ghost" size="sm" aria-pressed={current} onClick={onSelect}
      className={cn(rowClass, current && 'bg-secondary text-secondary-foreground hover:bg-secondary hover:text-secondary-foreground')}>
      <span aria-hidden="true" className="grid size-[18px] shrink-0 place-items-center text-muted-foreground">{icon}</span>
      <span className="min-w-0 flex-1 truncate">{label}</span>
    </Button>
  </li>
}

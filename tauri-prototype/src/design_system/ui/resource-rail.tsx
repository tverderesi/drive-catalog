// Adapted from the Panelo UI Resource Sidebar Row and Glyph (MIT).
// Copyright (c) 2026 Raycanvas. See ../../../licenses/panelo-ui.txt.
import type { ReactNode } from 'react'
import { cn } from '../cn.ts'
import { Button } from './button.tsx'

export function ResourceRail({ children }: { children: ReactNode }) {
  return <aside className="min-w-0 space-y-5 overflow-auto border-b border-library-sash bg-library-rail px-3.5 py-5 lg:border-e-4 lg:border-b-0">
    {children}
  </aside>
}

export function ResourceRailGroup({ label, children }: { label: string; children: ReactNode }) {
  return <nav aria-label={label} className="space-y-0.5 [&+nav]:border-t [&+nav]:border-library-divider [&+nav]:pt-4">
    <p className="truncate px-2 text-xs leading-5 font-bold uppercase text-muted-foreground">{label}</p>
    <ul className="flex flex-wrap gap-0.5 lg:grid">{children}</ul>
  </nav>
}

const rowClass =
  'flex h-9 min-w-0 cursor-pointer items-center justify-start gap-2 rounded-none px-4 text-start text-sm leading-5 font-normal text-foreground transition-colors hover:bg-foreground/[0.05] hover:text-foreground motion-reduce:transition-none lg:w-full'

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

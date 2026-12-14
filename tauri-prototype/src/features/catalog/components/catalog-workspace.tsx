import { useRef, useState, type CSSProperties } from 'react'
import { useTranslation } from 'react-i18next'
import { CatalogToolbar } from './catalog-toolbar.tsx'
import { CatalogSidebar } from './catalog-sidebar.tsx'
import { CatalogInspector } from './catalog-inspector.tsx'
import { CatalogResults } from './catalog-results.tsx'

import type { InspectorDock } from '../entities/catalog.ts'

const defaultWidth = 318
const minimum = 240
const maximum = 440
const step = 16
const clamp = (width: number) => Math.max(minimum, Math.min(maximum, Math.round(width)))

export function CatalogWorkspace() {
  const { t } = useTranslation()
  const [visible, setVisible] = useState(true)
  const [width, setWidth] = useState(defaultWidth)
  const [dock, setDock] = useState<InspectorDock>('right')
  const drag = useRef<{ pointerId: number; x: number; width: number } | null>(null)
  const columns = !visible ? 'lg:grid-cols-[var(--library-rail)_minmax(0,1fr)]' : dock === 'left'
    ? 'lg:grid-cols-[var(--library-rail)_var(--inspector-width)_minmax(0,1fr)]'
    : 'lg:grid-cols-[var(--library-rail)_minmax(0,1fr)_var(--inspector-width)]'
  const inspector = visible && (
    <div className={'relative min-h-0 min-w-0 border-border/75 ' + (dock === 'right' ? 'lg:border-s' : 'lg:border-e')}>
      <div role="separator" tabIndex={0} aria-label={t('resizeInspector')}
        aria-controls="selected-file-inspector" aria-orientation="vertical"
        aria-valuemin={minimum} aria-valuemax={maximum} aria-valuenow={width}
        className={'absolute inset-y-0 z-10 hidden w-2 touch-none cursor-col-resize hover:bg-ring/25 focus-visible:bg-ring/25 focus-visible:outline-2 focus-visible:outline-ring lg:block ' +
          (dock === 'right' ? '-left-1' : '-right-1')}
        onPointerDown={event => {
          if (event.button !== 0) return
          event.currentTarget.focus()
          event.currentTarget.setPointerCapture(event.pointerId)
          drag.current = { pointerId: event.pointerId, x: event.clientX, width }
        }}
        onPointerMove={event => {
          const start = drag.current
          if (start?.pointerId !== event.pointerId) return
          setWidth(clamp(start.width + (event.clientX - start.x) * (dock === 'right' ? -1 : 1)))
        }}
        onLostPointerCapture={() => { drag.current = null }}
        onKeyDown={event => {
          if (event.key === 'Home' || event.key === 'End') {
            event.preventDefault()
            setWidth(event.key === 'Home' ? minimum : maximum)
          } else if (event.key === 'ArrowLeft' || event.key === 'ArrowRight') {
            event.preventDefault()
            const direction = event.key === 'ArrowLeft' ? -1 : 1
            setWidth(current => clamp(current + direction * step * (dock === 'right' ? -1 : 1)))
          }
        }} />
      <CatalogInspector />
    </div>
  )
  return <div className="min-h-screen bg-card lg:grid lg:h-screen lg:grid-rows-[var(--library-header)_minmax(0,1fr)_var(--library-footer)]">
    <CatalogToolbar inspectorVisible={visible} onToggleInspector={() => setVisible(value => !value)}
      dock={dock} onDock={setDock} />
    <div className={'min-h-0 lg:grid ' + columns} style={{ '--inspector-width': width + 'px' } as CSSProperties}>
      <CatalogSidebar />
      {dock === 'left' && inspector}
      <main className="min-w-0 space-y-4 overflow-auto p-4 lg:p-6">
        <CatalogResults />
      </main>
      {dock === 'right' && inspector}
    </div>
    <footer className="flex flex-wrap items-center justify-between gap-2 border-t border-border/75 bg-background px-4 py-2 text-xs text-muted-foreground">
      <span>{t('prototype')}</span><span>{t('browseKeys')}</span>
    </footer>
  </div>
}

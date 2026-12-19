import { useState, type CSSProperties } from 'react'
import { PaneResizeHandle } from '@tverderesi/tessellate/pane-resize-handle'
import { useTranslation } from 'react-i18next'
import { CatalogToolbar } from './catalog-toolbar.tsx'
import { CatalogSidebar } from './catalog-sidebar.tsx'
import { CatalogInspector } from './catalog-inspector.tsx'
import { CatalogResults } from './catalog-results.tsx'

import { useCatalogContext } from '../context/catalog-context.tsx'
import { isSavedFileView, type InspectorDock } from '../entities/catalog.ts'

const defaultWidth = 318
const minimum = 240
const maximum = 440

export function CatalogWorkspace() {
  const { t } = useTranslation()
  const { view } = useCatalogContext()
  const [visible, setVisible] = useState(true)
  const [width, setWidth] = useState(defaultWidth)
  const [dock, setDock] = useState<InspectorDock>('right')
  const showInspector = visible && !isSavedFileView(view)
  const columns = !showInspector ? 'lg:grid-cols-[var(--library-rail)_minmax(0,1fr)]' : dock === 'left'
    ? 'lg:grid-cols-[var(--library-rail)_var(--inspector-width)_minmax(0,1fr)]'
    : 'lg:grid-cols-[var(--library-rail)_minmax(0,1fr)_var(--inspector-width)]'
  const inspector = showInspector && (
    <div className={'relative min-h-0 min-w-0 border-library-sash ' + (dock === 'right' ? 'lg:border-s-4' : 'lg:border-e-4')}>
      <PaneResizeHandle aria-label={t('resizeInspector')}
        aria-controls="selected-file-inspector" value={width}
        min={minimum} max={maximum} growthDirection={dock === 'right' ? -1 : 1}
        onValueChange={setWidth}
        className={'absolute inset-y-0 z-10 hidden w-2 touch-none cursor-col-resize hover:bg-ring/25 focus-visible:bg-ring/25 focus-visible:outline-2 focus-visible:outline-ring lg:block ' +
          (dock === 'right' ? '-left-1.5' : '-right-1.5')} />
      <CatalogInspector />
    </div>
  )
  return <div className="min-h-screen bg-card lg:grid lg:h-screen lg:grid-rows-[var(--library-header)_minmax(0,1fr)_var(--library-footer)]">
    <CatalogToolbar inspectorVisible={showInspector} onToggleInspector={() => setVisible(value => !value)}
      dock={dock} onDock={setDock} />
    <div className={'min-h-0 lg:grid ' + columns} style={{ '--inspector-width': width + 'px' } as CSSProperties}>
      <CatalogSidebar />
      {dock === 'left' && inspector}
      <main className="min-w-0 p-4 lg:flex lg:min-h-0 lg:flex-col lg:px-[16px] lg:pb-0 lg:pt-0">
        <CatalogResults />
      </main>
      {dock === 'right' && inspector}
    </div>
    <footer className="flex flex-wrap items-center justify-between gap-2 bg-library-footer px-4 py-2 text-xs text-muted-foreground">
      <span>{t('prototype')}</span><span>{t(view === 'duplicates' ? 'duplicateFooter' : view === 'organized' ? 'organizedFooter' : view === 'list' ? 'listBrowseKeys' : 'browseKeys')}</span>
    </footer>
  </div>
}

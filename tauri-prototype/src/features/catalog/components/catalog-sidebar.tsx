import { HardDrive } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { Button } from '../../../design_system/ui/button.tsx'
import { useCatalogContext } from '../context/catalog-context.tsx'
import { catalogFilters } from '../entities/catalog.ts'

const navButton = 'justify-start aria-pressed:bg-secondary aria-pressed:font-semibold'

export function CatalogSidebar() {
  const { t } = useTranslation()
  const { filter, setFilter, inventory, driveFilter, setDriveFilter } = useCatalogContext()
  const drives = [...new Set(inventory.map(entry => entry.drive))].sort()
  return <aside className="space-y-4 overflow-auto border-b bg-secondary/40 p-3 lg:border-e lg:border-b-0">
    <div className="space-y-1">
      <div className="px-2 text-xs font-semibold text-muted-foreground uppercase">{t('library')}</div>
      <nav aria-label={t('library')} className="flex flex-wrap gap-1 lg:grid">
        {catalogFilters.map(kind => <Button key={kind} type="button" size="sm" variant="ghost"
          aria-pressed={kind === filter} className={navButton} onClick={() => setFilter(kind)}>
          {t(kind === 'all' ? 'allFiles' : kind + 'Filter')}
        </Button>)}
      </nav>
    </div>
    <div className="space-y-1">
      <div className="px-2 text-xs font-semibold text-muted-foreground uppercase">{t('drives')}</div>
      <nav aria-label={t('drives')} className="flex flex-wrap gap-1 lg:grid">
        {['', ...drives].map(drive => <Button key={drive} type="button" size="sm" variant="ghost"
          aria-pressed={drive === driveFilter} className={navButton} onClick={() => setDriveFilter(drive)}>
          <HardDrive aria-hidden="true" />{drive || t('allDrives')}
        </Button>)}
      </nav>
    </div>
  </aside>
}

import { Film, HardDrive, LayoutGrid, Tv } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { ResourceRail, ResourceRailChoice, ResourceRailGroup } from '../../../design_system/ui/resource-rail.tsx'
import { useCatalogContext } from '../context/catalog-context.tsx'
import { catalogFilters } from '../entities/catalog.ts'

const categoryIcons = { all: LayoutGrid, movie: Film, show: Tv }

export function CatalogSidebar() {
  const { t } = useTranslation()
  const { filter, setFilter, inventory, driveFilter, setDriveFilter } = useCatalogContext()
  const drives = [...new Set(inventory.map(entry => entry.drive))].sort()
  return <ResourceRail>
    <ResourceRailGroup label={t('library')}>
      {catalogFilters.map(kind => {
        const Icon = categoryIcons[kind]
        return <ResourceRailChoice key={kind} icon={<Icon />} label={t(kind === 'all' ? 'allFiles' : kind + 'Filter')}
          current={kind === filter} onSelect={() => setFilter(kind)} />
      })}
    </ResourceRailGroup>
    <ResourceRailGroup label={t('drives')}>
      {['', ...drives].map(drive => <ResourceRailChoice key={drive} icon={<HardDrive />}
        label={drive || t('allDrives')} current={drive === driveFilter} onSelect={() => setDriveFilter(drive)} />)}
    </ResourceRailGroup>
  </ResourceRail>
}

import { Disc3, File, Film, Gamepad2, HardDrive, Image, LayoutGrid, Package, Tv } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { ResourceRail, ResourceRailChoice, ResourceRailGroup } from '../../../design_system/ui/resource-rail.tsx'
import { useCatalogContext } from '../context/catalog-context.tsx'
import { catalogFilters, isSavedFileView } from '../entities/catalog.ts'
import { organizedCategories } from '../entities/organized-inventory.ts'

const organizedIcons = { all: LayoutGrid, disc: Disc3, game: Gamepad2, movie: Film, other: File, picture: Image, software: Package, show: Tv }
const categoryIcons = { all: LayoutGrid, movie: Film, show: Tv }

export function CatalogSidebar() {
  const { t } = useTranslation()
  const { filter, setFilter, driveLabels, driveFilter, setDriveFilter, view, organized } = useCatalogContext()
  return <ResourceRail>
    <ResourceRailGroup label={t('library')}>
      {isSavedFileView(view) ? (['all', ...organizedCategories] as const).map(category => {
        const Icon = organizedIcons[category]
        return <ResourceRailChoice key={category} icon={<Icon />} label={t(category === 'all' ? 'allFiles' : category + 'OrganizedCategory')}
          current={category === organized.filter} onSelect={() => organized.setFilter(category)} />
      }) : catalogFilters.map(kind => {
        const Icon = categoryIcons[kind]
        return <ResourceRailChoice key={kind} icon={<Icon />} label={t(kind === 'all' ? 'allFiles' : kind + 'Filter')}
          current={kind === filter} onSelect={() => setFilter(kind)} />
      })}
    </ResourceRailGroup>
    <ResourceRailGroup label={t('drives')}>
      {['', ...driveLabels].map(drive => <ResourceRailChoice key={drive} icon={<HardDrive />}
        label={drive || t('allDrives')} current={drive === driveFilter} onSelect={() => setDriveFilter(drive)} />)}
    </ResourceRailGroup>
  </ResourceRail>
}

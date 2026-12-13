import { LibraryBig } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { Button } from '../../../design_system/ui/button.tsx'
import { useCatalogContext } from '../context/catalog-context.tsx'
import { catalogFilters } from '../entities/catalog.ts'

export function CatalogSidebar() {
  const { t } = useTranslation()
  const { filter, setFilter } = useCatalogContext()
  return <aside className="space-y-4 border-b bg-secondary/40 p-4 md:border-r md:border-b-0 md:p-6">
    <div className="flex items-center gap-2 text-lg font-bold">
      <LibraryBig aria-hidden="true" className="size-5 text-primary" />{t('appTitle')}
    </div>
    <nav aria-label={t('library')} className="flex flex-wrap gap-1 md:grid">
      {catalogFilters.map(kind => (
        <Button key={kind} type="button" variant="ghost" aria-pressed={kind === filter}
          className="justify-start aria-pressed:bg-secondary aria-pressed:font-semibold"
          onClick={() => setFilter(kind)}>
          {t(kind + 'Filter')}
        </Button>
      ))}
    </nav>
    <p className="text-sm text-muted-foreground">{t('prototype')}</p>
  </aside>
}

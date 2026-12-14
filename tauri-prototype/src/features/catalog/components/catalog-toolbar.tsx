import { Ellipsis, PanelRight } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { Button } from '../../../design_system/ui/button.tsx'
import { CommandPalette } from '../../../design_system/ui/command-palette.tsx'
import { DropdownMenu, DropdownMenuContent, DropdownMenuRadioGroup, DropdownMenuRadioItem,
  DropdownMenuTrigger } from '../../../design_system/ui/dropdown-menu.tsx'
import { Input } from '../../../design_system/ui/input.tsx'
import { Label } from '../../../design_system/ui/label.tsx'
import { useCatalogContext } from '../context/catalog-context.tsx'
import { scoreCatalogSearch } from '../entities/catalog.ts'
import type { InspectorDock } from '../entities/catalog.ts'

export function CatalogToolbar({ inspectorVisible, onToggleInspector, dock, onDock }: {
  inspectorVisible: boolean; onToggleInspector: () => void;
  dock: InspectorDock; onDock: (side: InspectorDock) => void;
}) {
  const { t, i18n } = useTranslation()
  const { search, setSearch, inventory, revealEntry } = useCatalogContext()
  return <header className="flex flex-wrap items-center justify-between gap-2 border-b bg-background px-4 py-2">
    <div className="font-bold">{t('appTitle')}</div>
    <div className="flex flex-wrap items-center gap-2">
      <Label htmlFor="catalog-search" className="sr-only">{t('search')}</Label>
      <Input id="catalog-search" className="w-44 sm:w-64" type="search" value={search}
        onChange={event => setSearch(event.target.value)} placeholder={t('searchHint')} />
      <CommandPalette labels={{ title: t('askCatalog'), description: t('askDescription'),
        input: t('askHint'), empty: t('empty'), close: t('close') }}
        filter={(_value, phrase, keywords) => scoreCatalogSearch(phrase, keywords ?? [], i18n.language)}
        actions={inventory.map(entry => ({
          id: entry.id,
          label: `${entry.title} (${entry.year})`,
          detail: entry.drive,
          keywords: [entry.title, entry.creator, entry.drive, String(entry.year)],
          run: () => revealEntry(entry.id),
        }))} />
      <Button type="button" variant="ghost" size="icon-sm" aria-expanded={inspectorVisible}
        aria-controls={inspectorVisible ? 'selected-file-inspector' : undefined}
        aria-label={t(inspectorVisible ? 'hideInspector' : 'showInspector')}
        title={t(inspectorVisible ? 'hideInspector' : 'showInspector')} onClick={onToggleInspector}>
        <PanelRight aria-hidden="true" />
      </Button>
      <DropdownMenu>
        <DropdownMenuTrigger asChild>
          <Button type="button" variant="ghost" size="icon-sm" aria-label={t('inspectorPlacement')}>
            <Ellipsis aria-hidden="true" />
          </Button>
        </DropdownMenuTrigger>
        <DropdownMenuContent align="end">
          <DropdownMenuRadioGroup value={dock} onValueChange={value => {
            if (value === 'left' || value === 'right') onDock(value)
          }}>
            <DropdownMenuRadioItem value="left">{t('dockLeft')}</DropdownMenuRadioItem>
            <DropdownMenuRadioItem value="right">{t('dockRight')}</DropdownMenuRadioItem>
          </DropdownMenuRadioGroup>
        </DropdownMenuContent>
      </DropdownMenu>
    </div>
  </header>
}

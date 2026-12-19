import { Ellipsis, PanelLeft, PanelRight, Search, SunMoon } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { appearances, isAppearance, setAppearance, useAppearance } from '../../../design_system/appearance.ts'
import { Button } from '../../../design_system/ui/button.tsx'
import { CommandPalette } from '../../../design_system/ui/command-palette.tsx'
import { DropdownMenu, DropdownMenuContent, DropdownMenuRadioGroup, DropdownMenuRadioItem,
  DropdownMenuSeparator, DropdownMenuTrigger } from '../../../design_system/ui/dropdown-menu.tsx'
import { Input } from '../../../design_system/ui/input.tsx'
import { Label } from '../../../design_system/ui/label.tsx'
import { useCatalogContext } from '../context/catalog-context.tsx'
import { entryDriveLabels, isCatalogView, isSavedFileView, scoreCatalogSearch } from '../entities/catalog.ts'
import type { InspectorDock } from '../entities/catalog.ts'

export function CatalogToolbar({ inspectorVisible, onToggleInspector, dock, onDock }: {
  inspectorVisible: boolean; onToggleInspector: () => void;
  dock: InspectorDock; onDock: (side: InspectorDock) => void;
}) {
  const { t, i18n } = useTranslation()
  const { search, setSearch, inventory, revealEntry, view, setView } = useCatalogContext()
  const appearance = useAppearance()
  const appearanceLabels = { system: t('appearanceSystem'), light: t('appearanceLight'), dark: t('appearanceDark') }
  const InspectorIcon = dock === 'left' ? PanelLeft : PanelRight
  return <header className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2 border-b border-library-divider bg-background px-5 py-2">
    <div className="text-xl font-bold leading-6">{t('appTitle')}</div>
    <div className="flex min-w-0 max-w-full flex-wrap items-center gap-2">
      <Label htmlFor="catalog-search" className="sr-only">{t('search')}</Label>
      <div className="relative min-w-0">
        <Search aria-hidden="true" className="pointer-events-none absolute start-2.5 top-1/2 size-4 -translate-y-1/2 text-muted-foreground" />
        <Input id="catalog-search" className="h-8 w-44 max-w-full border-border bg-card ps-8 shadow-none sm:w-64" type="search" value={search}
          onChange={event => setSearch(event.target.value)} placeholder={t(isSavedFileView(view) ? 'organizedSearchHint' : 'searchHint')} />
      </div>
      <CommandPalette launcherStyle="toolbar" labels={{ title: t('askCatalog'), description: t('askDescription'),
        input: t('askHint'), empty: t('empty'), close: t('close') }}
        filter={(_value, phrase, keywords) => scoreCatalogSearch(phrase, keywords ?? [], i18n.language)}
        actions={inventory.map(entry => {
          const drives = entryDriveLabels(entry)
          return {
            id: entry.id,
            label: `${entry.title} (${entry.year})`,
            detail: drives.join(' · '),
            keywords: [entry.title, entry.creator, ...drives, String(entry.year)],
            run: () => revealEntry(entry.id),
          }
        })} />
      <div className="flex items-center gap-0.5 border-s border-border/75 ps-1.5">
        <DropdownMenu>
          <DropdownMenuTrigger asChild>
            <Button type="button" variant="ghost" size="icon-sm" aria-label={t('appearance')} title={t('appearance')}>
              <SunMoon aria-hidden="true" />
            </Button>
          </DropdownMenuTrigger>
          <DropdownMenuContent align="end">
            <DropdownMenuRadioGroup value={appearance} onValueChange={value => {
              if (isAppearance(value)) setAppearance(value)
            }}>
              {appearances.map(mode => <DropdownMenuRadioItem key={mode} value={mode}>
                {appearanceLabels[mode]}
              </DropdownMenuRadioItem>)}
            </DropdownMenuRadioGroup>
          </DropdownMenuContent>
        </DropdownMenu>
        {!isSavedFileView(view) && <Button type="button" variant="ghost" size="icon-sm" aria-expanded={inspectorVisible}
          aria-controls={inspectorVisible ? 'selected-file-inspector' : undefined}
          aria-label={t(inspectorVisible ? 'hideInspector' : 'showInspector')}
          title={t(inspectorVisible ? 'hideInspector' : 'showInspector')} onClick={onToggleInspector}>
          <InspectorIcon aria-hidden="true" />
        </Button>}
        <DropdownMenu>
          <DropdownMenuTrigger asChild>
            <Button type="button" variant="ghost" size="icon-sm" aria-label={t('viewOptions')}>
              <Ellipsis aria-hidden="true" />
            </Button>
          </DropdownMenuTrigger>
          <DropdownMenuContent align="end">
            <DropdownMenuRadioGroup aria-label={t('catalogView')} value={view} onValueChange={value => {
              if (isCatalogView(value)) setView(value)
            }}>
              <DropdownMenuRadioItem value="covers">{t('covers')}</DropdownMenuRadioItem>
              <DropdownMenuRadioItem value="list">{t('listView')}</DropdownMenuRadioItem>
              <DropdownMenuRadioItem value="organized">{t('organizedView')}</DropdownMenuRadioItem>
              <DropdownMenuRadioItem value="duplicates">{t('duplicateView')}</DropdownMenuRadioItem>
            </DropdownMenuRadioGroup>
            {!isSavedFileView(view) && <>
              <DropdownMenuSeparator />
              <DropdownMenuRadioGroup aria-label={t('inspectorPlacement')} value={dock} onValueChange={value => {
                if (value === 'left' || value === 'right') onDock(value)
              }}>
                <DropdownMenuRadioItem value="left">{t('dockLeft')}</DropdownMenuRadioItem>
                <DropdownMenuRadioItem value="right">{t('dockRight')}</DropdownMenuRadioItem>
              </DropdownMenuRadioGroup>
            </>}
          </DropdownMenuContent>
        </DropdownMenu>
      </div>
    </div>
  </header>
}

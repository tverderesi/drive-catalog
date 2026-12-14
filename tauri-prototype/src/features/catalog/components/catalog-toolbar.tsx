import { useTranslation } from 'react-i18next'
import { Badge } from '../../../design_system/ui/badge.tsx'
import { CommandPalette } from '../../../design_system/ui/command-palette.tsx'
import { Input } from '../../../design_system/ui/input.tsx'
import { Label } from '../../../design_system/ui/label.tsx'
import { NativeSelect, NativeSelectOption } from '../../../design_system/ui/native-select.tsx'
import { useCatalogContext } from '../context/catalog-context.tsx'
import { scoreCatalogSearch } from '../entities/catalog.ts'

const languageNames = { en: 'English', 'pt-BR': 'Português (Brasil)', es: 'Español' }

export function CatalogToolbar() {
  const { t, i18n } = useTranslation()
  const { search, setSearch, sort, setSort, inventory, revealEntry } = useCatalogContext()
  return <header className="space-y-3">
    <Badge variant="secondary">{t('readOnly')}</Badge>
    <h1 className="text-3xl font-bold tracking-tight md:text-4xl">{t('covers')}</h1>
    <div className="flex flex-wrap items-end gap-3">
      <div className="grid w-full gap-2 sm:w-60">
        <Label htmlFor="catalog-search">{t('search')}</Label>
        <Input id="catalog-search" type="search" value={search}
          onChange={event => setSearch(event.target.value)} placeholder={t('searchHint')} />
      </div>
      <div className="grid gap-2">
        <Label htmlFor="catalog-sort">{t('sort')}</Label>
        <NativeSelect id="catalog-sort" value={sort}
          onChange={event => setSort(event.target.value === 'year' ? 'year' : 'title')}>
          <NativeSelectOption value="title">{t('titleSort')}</NativeSelectOption>
          <NativeSelectOption value="year">{t('yearSort')}</NativeSelectOption>
        </NativeSelect>
      </div>
      <div className="grid gap-2">
        <Label htmlFor="catalog-language">{t('language')}</Label>
        <NativeSelect id="catalog-language" value={i18n.language}
          onChange={event => { void i18n.changeLanguage(event.target.value) }}>
          {Object.entries(languageNames).map(([key, name]) => (
            <NativeSelectOption key={key} value={key}>{name}</NativeSelectOption>
          ))}
        </NativeSelect>
      </div>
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
    </div>
  </header>
}

import { useEffect } from 'react'
import { HardDrive } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { Button } from '../../../design_system/ui/button.tsx'
import { CoverPlaceholder } from '../../../design_system/ui/cover-placeholder.tsx'
import { Label } from '../../../design_system/ui/label.tsx'
import { NativeSelect, NativeSelectOption } from '../../../design_system/ui/native-select.tsx'
import { KeyboardGrid } from '../../../design_system/ui/keyboard-grid.tsx'
import { useCatalogContext } from '../context/catalog-context.tsx'
import { coverDomId } from '../entities/catalog.ts'

const languageNames = { en: 'English', 'pt-BR': 'Português (Brasil)', es: 'Español' }

export function CatalogResults() {
  const { t, i18n } = useTranslation()
  const { filter, sort, setSort, entries } = useCatalogContext()

  return <>
    <header className="flex flex-wrap items-end justify-between gap-3 border-b pb-3">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">{t(filter === 'all' ? 'allFiles' : filter + 'Filter')}</h1>
        <p className="text-sm text-muted-foreground">{t('resultCount', { count: entries.length })}</p>
      </div>
      <div className="flex flex-wrap gap-2">
        <Label htmlFor="catalog-sort" className="sr-only">{t('sort')}</Label>
        <NativeSelect id="catalog-sort" size="sm" value={sort}
          onChange={event => setSort(event.target.value === 'year' ? 'year' : 'title')}>
          <NativeSelectOption value="title">{t('titleSort')}</NativeSelectOption>
          <NativeSelectOption value="year">{t('yearSort')}</NativeSelectOption>
        </NativeSelect>
        <Label htmlFor="catalog-language" className="sr-only">{t('language')}</Label>
        <NativeSelect id="catalog-language" size="sm" value={i18n.language}
          onChange={event => { void i18n.changeLanguage(event.target.value) }}>
          {Object.entries(languageNames).map(([key, name]) => (
            <NativeSelectOption key={key} value={key}>{name}</NativeSelectOption>
          ))}
        </NativeSelect>
      </div>
    </header>
    <CoverResults />
  </>
}

function CoverResults() {
  const { t } = useTranslation()
  const { entries, state, retry, selected, setSelection, reveal } = useCatalogContext()
  useEffect(() => {
    if (reveal) document.getElementById(coverDomId(reveal.id))?.focus()
  }, [reveal])
  if (state === 'pending') return <p role="status">{t('loading')}</p>
  if (state === 'error') {
    return <div role="alert" className="flex flex-wrap items-center gap-2">
      {t('error')} <Button type="button" variant="outline" onClick={() => { void retry() }}>{t('retry')}</Button>
    </div>
  }
  if (entries.length === 0) return <p role="status">{t('empty')}</p>

  return <KeyboardGrid data-catalog-populated="" aria-label={t('covers')} className="grid grid-cols-[repeat(auto-fill,minmax(8.5rem,1fr))] gap-3">
    {entries.map(entry => <li key={entry.id} className="min-w-0">
      <button id={coverDomId(entry.id)} type="button" data-grid-keyboard aria-pressed={selected?.id === entry.id}
        className="grid h-full w-full min-w-0 content-start gap-1 rounded-xl p-2 text-start hover:bg-muted aria-pressed:bg-secondary"
        onClick={() => setSelection(entry.id)}
        onKeyDown={event => { if (event.key === 'Escape') setSelection(undefined) }}>
        <CoverPlaceholder artKey={entry.id} tone={entry.palette} />
        <strong className="break-words">{entry.title} ({entry.year})</strong>
        <span className="text-sm text-muted-foreground">{entry.creator}</span>
        <span className="flex items-center gap-1 text-sm text-muted-foreground">
          <HardDrive aria-hidden="true" className="size-3.5 shrink-0" />{entry.drive}
        </span>
      </button>
    </li>)}
  </KeyboardGrid>
}

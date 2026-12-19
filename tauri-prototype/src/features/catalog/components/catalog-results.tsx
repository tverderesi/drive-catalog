import { useEffect, useRef, useState } from 'react'
import { HardDrive } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { Button } from '../../../design_system/ui/button.tsx'
import { CoverPlaceholder } from '../../../design_system/ui/cover-placeholder.tsx'
import { Label } from '../../../design_system/ui/label.tsx'
import { NativeSelect, NativeSelectOption } from '../../../design_system/ui/native-select.tsx'
import { KeyboardGrid, gridColumnCount } from '@tverderesi/tessellate/keyboard-grid'
import { useCatalogContext } from '../context/catalog-context.tsx'
import { catalogResultDomId, isSavedFileView, seasonNumbers } from '../entities/catalog.ts'
import { CatalogDuplicateReview } from './catalog-duplicate-review.tsx'
import { CatalogOrganizedList } from './catalog-organized-list.tsx'
import { CatalogList } from './catalog-list.tsx'
import { CatalogEpisodeList } from './catalog-episode-list.tsx'

const languageNames = { en: 'English', 'pt-BR': 'Português (Brasil)', es: 'Español' }

export function CatalogResults() {
  const { t, i18n } = useTranslation()
  const { filter, sort, setSort, entries, view, state, retry, reveal } = useCatalogContext()
  useEffect(() => {
    if (reveal) document.getElementById(catalogResultDomId(reveal.id))?.focus()
  }, [reveal])

  const isOrganized = view === 'organized'
  const reviewing = view === 'duplicates'
  return <>
    <header className="flex flex-wrap items-start justify-between gap-3 border-b-[3px] border-library-divider px-2 pb-3 lg:shrink-0 lg:px-[9px] lg:pb-[18px] lg:pt-5">
      <div>
        <h1 className="text-[30px] font-bold leading-9">{t(reviewing ? 'duplicateView' : isOrganized ? 'organizedView' : filter === 'all' ? 'allFiles' : filter + 'Filter')}</h1>
        <p className="mt-1 text-sm leading-5 text-muted-foreground">{reviewing ? t('duplicateNotice') : isOrganized ? t('organizedNotice') : t('resultCount', { count: entries.length })}</p>
      </div>
      <div className="flex flex-wrap gap-2 lg:pt-1">
        {!isSavedFileView(view) && <>
          <Label htmlFor="catalog-sort" className="sr-only">{t('sort')}</Label>
          <NativeSelect id="catalog-sort" size="sm" value={sort}
            onChange={event => setSort(event.target.value === 'year' ? 'year' : 'title')}>
            <NativeSelectOption value="title">{t('titleSort')}</NativeSelectOption>
            <NativeSelectOption value="year">{t('yearSort')}</NativeSelectOption>
          </NativeSelect>
        </>}
        <Label htmlFor="catalog-language" className="sr-only">{t('language')}</Label>
        <NativeSelect id="catalog-language" size="sm" value={i18n.language}
          onChange={event => { void i18n.changeLanguage(event.target.value) }}>
          {Object.entries(languageNames).map(([key, name]) => (
            <NativeSelectOption key={key} value={key}>{name}</NativeSelectOption>
          ))}
        </NativeSelect>
      </div>
    </header>
    <div className="mt-[5px] min-h-0 lg:flex-1 lg:overflow-y-auto">
      {reviewing ? <CatalogDuplicateReview /> : isOrganized ? <CatalogOrganizedList /> : state === 'pending' ? <p role="status">{t('loading')}</p> :
        state === 'error' ? <div role="alert" className="flex flex-wrap items-center gap-2">
          {t('error')} <Button type="button" variant="outline" onClick={() => { void retry() }}>{t('retry')}</Button>
        </div> : entries.length === 0 ? <p role="status">{t('empty')}</p> :
          view === 'list' ? <CatalogList /> : <CoverResults />}
    </div>
  </>
}

function CoverResults() {
  const { t } = useTranslation()
  const { entries, selected, setSelection } = useCatalogContext()
  const container = useRef<HTMLUListElement>(null)
  const [columns, setColumns] = useState(1)
  useEffect(() => {
    const list = container.current
    if (!list) return
    const measure = () => setColumns(gridColumnCount(list))
    const observer = new ResizeObserver(measure)
    observer.observe(list)
    measure()
    return () => observer.disconnect()
  }, [entries.length])

  const show = selected?.kind === 'show' ? selected : undefined
  const showIndex = show ? entries.findIndex(entry => entry.id === show.id) : -1
  const rowEnd = Math.min(entries.length - 1, Math.ceil((showIndex + 1) / columns) * columns - 1)

  const rows = entries.map(entry => (
    <li key={`cover-${entry.id}`} className="min-w-0">
      <button id={catalogResultDomId(entry.id)} type="button" data-grid-keyboard aria-pressed={selected?.id === entry.id}
        aria-expanded={entry.kind === 'show' ? show?.id === entry.id : undefined}
        className="grid min-h-[246px] w-full min-w-0 content-start gap-0.5 rounded-xl px-2 pt-1.5 pb-2 text-start focus-visible:-outline-offset-2 lg:px-[8px] lg:pt-[8px] hover:bg-muted aria-pressed:bg-secondary"
        onClick={() => setSelection(entry.kind === 'show' && show?.id === entry.id ? undefined : entry.id)}
        onKeyDown={event => { if (event.key === 'Escape') setSelection(undefined) }}>
        <CoverPlaceholder artKey={entry.id} tone={entry.palette} />
        <strong className="mt-1 truncate text-sm leading-5" title={entry.kind === 'movie' ? `${entry.title} (${entry.year})` : entry.title}>{entry.title}{entry.kind === 'movie' ? ` (${entry.year})` : ''}</strong>
        {entry.kind === 'show' ? <span className="grid text-xs leading-4 text-muted-foreground">
          <span>{t('seasonCount', { count: seasonNumbers(entry.episodes).length })}</span>
          <span>{t('episodeCount', { count: entry.episodes.length })}</span>
        </span> : <>
          <span className="truncate text-xs leading-4 text-muted-foreground">{entry.creator}</span>
          <span className="flex items-center gap-1 text-xs leading-4 text-muted-foreground">
            <HardDrive aria-hidden="true" className="size-3.5 shrink-0" />{entry.drive}
          </span>
        </>}
      </button>
    </li>
  ))
  if (show && showIndex >= 0) {
    // A sibling key preserves the panel when another cover becomes the row end.
    rows.splice(rowEnd + 1, 0, <li key={`episodes-${show.id}`} className="col-span-full">
      <CatalogEpisodeList show={show} />
    </li>)
  }

  return <KeyboardGrid ref={container} data-catalog-populated="" aria-label={t('covers')}
    className="grid grid-cols-[repeat(auto-fill,minmax(122px,1fr))] gap-3 px-0.5 pt-2 lg:grid-cols-[repeat(auto-fill,139px)] lg:gap-x-0 lg:gap-y-[12px] lg:px-[3px] lg:pt-[11px]">
    {rows}
  </KeyboardGrid>
}

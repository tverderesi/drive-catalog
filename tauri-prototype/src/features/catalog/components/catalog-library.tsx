import { useRef } from 'react'
import { useTranslation } from 'react-i18next'
import './catalog-layout.css'
import { useCatalogContext } from '../context/catalog-context.tsx'
import { Badge } from '../../../design_system/ui/badge.tsx'
import { Button } from '../../../design_system/ui/button.tsx'
import { Card, CardContent, CardHeader } from '../../../design_system/ui/card.tsx'
import { CommandPalette } from '../../../design_system/ui/command-palette.tsx'
import { Input } from '../../../design_system/ui/input.tsx'
import { Label } from '../../../design_system/ui/label.tsx'
import { KeyboardGrid } from '../../../design_system/ui/keyboard-grid.tsx'
import { NativeSelect, NativeSelectOption } from '../../../design_system/ui/native-select.tsx'

const filters = ['all', 'movie', 'show'] as const
const languageNames = { en: 'English', 'pt-BR': 'Português (Brasil)', es: 'Español' }

export function CatalogLibrary() {
  const { t, i18n } = useTranslation()
  const catalog = useCatalogContext()
  const searchInput = useRef<HTMLInputElement>(null)
  return <main className="app">
    <aside className="sidebar">
      <div className="brand"><span aria-hidden="true">◈</span> {t('appTitle')}</div>
      <p className="caption">{t('library')}</p>
      <nav aria-label={t('library')}>
        {filters.map(kind => <Button key={kind} type="button" variant="ghost" aria-pressed={kind === catalog.filter}
          onClick={() => catalog.setFilter(kind)}>{t(kind + 'Filter')}</Button>)}
      </nav>
      <p className="prototype">{t('prototype')}</p>
    </aside>
    <section className="workspace">
      <header>
        <Badge variant="secondary" className="mb-2">{t('readOnly')}</Badge>
        <h1>{t('covers')}</h1>
        <div className="toolbar">
          <div className="toolbar-field">
            <Label htmlFor="catalog-search">{t('search')}</Label>
            <Input ref={searchInput} id="catalog-search" type="search" value={catalog.search}
              onChange={event => catalog.setSearch(event.target.value)} placeholder={t('searchHint')} />
          </div>
          <div className="toolbar-field">
            <Label htmlFor="catalog-sort">{t('sort')}</Label>
            <NativeSelect id="catalog-sort" value={catalog.sort}
              onChange={event => catalog.setSort(event.target.value === 'year' ? 'year' : 'title')}>
              <NativeSelectOption value="title">{t('titleSort')}</NativeSelectOption>
              <NativeSelectOption value="year">{t('yearSort')}</NativeSelectOption>
            </NativeSelect>
          </div>
          <div className="toolbar-field">
            <Label htmlFor="catalog-language">{t('language')}</Label>
            <NativeSelect id="catalog-language" value={i18n.language}
              onChange={event => { void i18n.changeLanguage(event.target.value) }}>
              {Object.entries(languageNames).map(([key, label]) =>
                <NativeSelectOption key={key} value={key}>{label}</NativeSelectOption>)}
            </NativeSelect>
          </div>
          <div className="self-end">
            <CommandPalette labels={{ title: t('commands'), description: t('commandDescription'),
              input: t('commandSearch'), empty: t('commandEmpty'), close: t('close') }}
              actions={[
                { id: 'search', label: t('search'), run: () => searchInput.current?.focus() },
                ...filters.map(kind => ({ id: kind, label: t(kind + 'Filter'), run: () => catalog.setFilter(kind) })),
                { id: 'sortTitle', label: t('titleSort'), run: () => catalog.setSort('title') },
                { id: 'sortYear', label: t('yearSort'), run: () => catalog.setSort('year') },
              ]} />
          </div>
        </div>
      </header>
      {catalog.state === 'pending' && <p role="status">{t('loading')}</p>}
      {catalog.state === 'error' && <div role="alert">{t('error')} <Button type="button" variant="outline" onClick={() => { void catalog.retry() }}>{t('retry')}</Button></div>}
      {catalog.state === 'success' && (catalog.entries.length === 0
        ? <p role="status">{t('empty')}</p>
        : <KeyboardGrid className="grid" aria-label={t('covers')}>
          {catalog.entries.map(entry => <li key={entry.id}>
            <button type="button" className="card" data-grid-keyboard aria-pressed={catalog.selected?.id === entry.id}
              onClick={() => catalog.setSelection(entry.id)}>
              <span className={'poster ' + entry.palette} aria-hidden="true"><span>{entry.title}</span></span>
              <strong>{entry.title} ({entry.year})</strong>
              <span className="creator">{entry.creator}</span>
              <span className="drive"><span aria-hidden="true">▣ </span>{entry.drive}</span>
            </button>
          </li>)}
        </KeyboardGrid>)}
      {catalog.selected && <section className="info" aria-label={t('fileInfo')}>
        <Card>
          <CardHeader><h2>{catalog.selected.title}</h2></CardHeader>
          <CardContent>
            <dl><dt>{t('creator')}</dt><dd>{catalog.selected.creator}</dd><dt>{t('drive')}</dt><dd>{catalog.selected.drive}</dd></dl>
          </CardContent>
        </Card>
      </section>}
    </section>
  </main>
}

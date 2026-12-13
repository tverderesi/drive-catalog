import { useTranslation } from 'react-i18next'
import { useCatalogContext } from '../context/catalog-context.tsx'

const filters = ['all', 'movie', 'show'] as const
const languageNames = { en: 'English', 'pt-BR': 'Português (Brasil)', es: 'Español' }

export function CatalogLibrary() {
  const { t, i18n } = useTranslation()
  const catalog = useCatalogContext()
  return <main className="app">
    <aside className="sidebar">
      <div className="brand"><span aria-hidden="true">◈</span> {t('appTitle')}</div>
      <p className="caption">{t('library')}</p>
      <nav aria-label={t('library')}>
        {filters.map(kind => <button key={kind} aria-pressed={kind === catalog.filter}
          onClick={() => catalog.setFilter(kind)}>{t(kind + 'Filter')}</button>)}
      </nav>
      <p className="prototype">{t('prototype')}</p>
    </aside>
    <section className="workspace">
      <header>
        <p className="caption">{t('readOnly')}</p>
        <h1>{t('covers')}</h1>
        <div className="toolbar">
          <label>{t('search')}<input type="search" value={catalog.search}
            onChange={event => catalog.setSearch(event.target.value)} placeholder={t('searchHint')} /></label>
          <label>{t('sort')}<select value={catalog.sort}
            onChange={event => catalog.setSort(event.target.value === 'year' ? 'year' : 'title')}>
            <option value="title">{t('titleSort')}</option><option value="year">{t('yearSort')}</option>
          </select></label>
          <label>{t('language')}<select value={i18n.language}
            onChange={event => { void i18n.changeLanguage(event.target.value) }}>
            {Object.entries(languageNames).map(([key, label]) => <option key={key} value={key}>{label}</option>)}
          </select></label>
        </div>
      </header>
      {catalog.state === 'pending' && <p role="status">{t('loading')}</p>}
      {catalog.state === 'error' && <div role="alert">{t('error')} <button onClick={() => { void catalog.retry() }}>{t('retry')}</button></div>}
      {catalog.state === 'success' && (catalog.entries.length === 0
        ? <p role="status">{t('empty')}</p>
        : <ul className="grid" aria-label={t('covers')}>
          {catalog.entries.map(entry => <li key={entry.id}>
            <button className="card" aria-pressed={catalog.selected?.id === entry.id}
              onClick={() => catalog.setSelection(entry.id)}>
              <span className={'poster ' + entry.palette} aria-hidden="true"><span>{entry.title}</span></span>
              <strong>{entry.title} ({entry.year})</strong>
              <span className="creator">{entry.creator}</span>
              <span className="drive"><span aria-hidden="true">▣ </span>{entry.drive}</span>
            </button>
          </li>)}
        </ul>)}
      {catalog.selected && <section className="info" aria-label={t('fileInfo')}>
        <h2>{catalog.selected.title}</h2>
        <dl><dt>{t('creator')}</dt><dd>{catalog.selected.creator}</dd><dt>{t('drive')}</dt><dd>{catalog.selected.drive}</dd></dl>
      </section>}
    </section>
  </main>
}

import { Fragment } from 'react'
import { useTranslation } from 'react-i18next'
import { useCatalogContext } from '../context/catalog-context.tsx'
import { catalogResultDomId, entryDriveLabels } from '../entities/catalog.ts'
import { CatalogEpisodeList } from './catalog-episode-list.tsx'

const headers = ['titleSort', 'year', 'creator', 'drives'] as const

export function CatalogList() {
  const { t } = useTranslation()
  const { entries, selected, setSelection } = useCatalogContext()
  return <div className="overflow-x-auto">
    <table aria-label={t('listView')} className="w-full border-collapse text-start text-sm">
      <thead className="text-muted-foreground">
        <tr>{headers.map(header => <th key={header} scope="col" className="border-b px-2 py-2 text-start font-medium">
          {t(header)}
        </th>)}</tr>
      </thead>
      <tbody>{entries.map(entry => {
        const active = selected?.id === entry.id
        const show = entry.kind === 'show' ? entry : undefined
        return <Fragment key={entry.id}>
          <tr className={active ? 'border-b bg-secondary' : 'border-b hover:bg-muted'}>
            <td className="p-2">
              <button type="button" id={catalogResultDomId(entry.id)} aria-pressed={active}
                aria-expanded={show ? active : undefined}
                className="rounded-sm text-start font-semibold focus-visible:outline-2 focus-visible:outline-ring"
                onClick={() => setSelection(show && active ? undefined : entry.id)}
                onKeyDown={event => { if (event.key === 'Escape') setSelection(undefined) }}>
                {entry.title}
              </button>
            </td>
            <td className="p-2 tabular-nums">{entry.year}</td>
            <td className="p-2">{entry.creator}</td>
            <td className="p-2">{entryDriveLabels(entry).join(' · ')}</td>
          </tr>
          {show && active && <tr><td colSpan={headers.length} className="px-2 py-1">
            <CatalogEpisodeList show={show} />
          </td></tr>}
        </Fragment>
      })}</tbody>
    </table>
  </div>
}

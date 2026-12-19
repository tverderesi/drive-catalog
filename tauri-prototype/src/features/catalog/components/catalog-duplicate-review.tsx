import { useTranslation } from 'react-i18next'
import { Button } from '../../../design_system/ui/button.tsx'
import { useCatalogContext } from '../context/catalog-context.tsx'
import { formatSize } from './file-size.ts'

export function CatalogDuplicateReview() {
  const { t, i18n } = useTranslation()
  const { duplicates: { groups, state, retry } } = useCatalogContext()
  if (state === 'pending') return <p role="status">{t('loading')}</p>
  if (state === 'error') return <div role="alert" className="flex flex-wrap items-center gap-2">
    {t('duplicateError')} <Button type="button" variant="outline" onClick={() => { void retry() }}>{t('retry')}</Button>
  </div>
  if (!groups.length) return <p role="status">{t('duplicateEmpty')}</p>

  return <div className="grid gap-3 p-1">
    {groups.map(group => <section key={group.key} aria-label={group.label}
      className="min-w-0 rounded-xl border border-library-divider bg-card p-3">
      <h2 className="mb-2 wrap-anywhere text-base font-semibold">{group.label}</h2>
      <ul className="grid gap-2">
        {group.rows.map(row => <li key={JSON.stringify([row.drive, row.relativePath])}
          className="grid min-w-0 gap-1 border-t border-library-divider pt-2 text-sm">
          <div className="wrap-anywhere">{row.relativePath}</div>
          <div className="flex flex-wrap gap-x-3 gap-y-1 text-xs text-muted-foreground">
            <span>{t('drive')}: {row.drive}</span>
            {row.resolution && <span>{row.resolution}</span>}
            <span>{formatSize(row.sizeBytes, i18n.language)}</span>
            <span>{t(row.hint)}</span>
          </div>
        </li>)}
      </ul>
    </section>)}
  </div>
}

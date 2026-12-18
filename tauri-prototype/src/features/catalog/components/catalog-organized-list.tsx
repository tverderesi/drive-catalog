import { ArrowDown, ArrowUp } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { Button } from '../../../design_system/ui/button.tsx'
import { useCatalogContext } from '../context/catalog-context.tsx'
import type { OrganizedSortKey } from '../entities/organized-inventory.ts'

const columns = [
  ['category', 'organizedCategory'], ['drive', 'drive'], ['relativePath', 'organizedPath'],
  ['resolution', 'organizedResolution'], ['sizeBytes', 'organizedSize'],
] as const satisfies readonly (readonly [OrganizedSortKey, string])[]

function formatSize(bytes: number, locale: string) {
  const units = ['B', 'KiB', 'MiB', 'GiB', 'TiB', 'PiB']
  let index = 0
  let value = bytes
  while (value >= 1024 && index < units.length - 1) {
    value /= 1024
    index += 1
  }
  const decimals = index === 0 ? 0 : 1
  return new Intl.NumberFormat(locale, { minimumFractionDigits: decimals, maximumFractionDigits: decimals }).format(value) + ' ' + units[index]
}

export function CatalogOrganizedList() {
  const { t, i18n } = useTranslation()
  const { organized: { rows, state, retry, sort, toggleSort } } = useCatalogContext()
  if (state === 'pending') return <p role="status">{t('loading')}</p>
  if (state === 'error') return <div role="alert" className="flex flex-wrap items-center gap-2">
    {t('organizedError')} <Button type="button" variant="outline" onClick={() => { void retry() }}>{t('retry')}</Button>
  </div>
  if (!rows.length) return <p role="status">{t('organizedEmpty')}</p>

  return <div className="overflow-x-auto">
    <table aria-label={t('organizedView')} className="w-full border-collapse text-start text-sm">
      <thead className="text-muted-foreground">
        <tr>{columns.map(([key, label]) => <th key={key} scope="col"
          aria-sort={sort.key === key ? (sort.descending ? 'descending' : 'ascending') : undefined}
          className="border-b border-library-divider px-2 py-1 text-start font-medium">
          <Button type="button" variant="ghost" size="sm" className="-ms-2" onClick={() => toggleSort(key)}>
            {t(label)}
            {sort.key === key && (sort.descending ? <ArrowDown aria-hidden="true" /> : <ArrowUp aria-hidden="true" />)}
          </Button>
        </th>)}</tr>
      </thead>
      <tbody>{rows.map(row => <tr key={JSON.stringify([row.drive, row.relativePath])} className="border-b border-library-divider">
        <td className="p-2">{t(row.category + 'OrganizedCategory')}</td>
        <td className="p-2">{row.drive}</td>
        <td className="min-w-38 wrap-anywhere p-2">{row.relativePath}</td>
        <td className="p-2 whitespace-nowrap tabular-nums">{row.resolution ?? '—'}</td>
        <td className="p-2 whitespace-nowrap tabular-nums">{formatSize(row.sizeBytes, i18n.language)}</td>
      </tr>)}</tbody>
    </table>
  </div>
}

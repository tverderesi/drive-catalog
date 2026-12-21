import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { FolderPlus } from 'lucide-react'
import { Button } from '../../../design_system/ui/button.tsx'
import { Input } from '../../../design_system/ui/input.tsx'
import { pageSize } from '../entities/catalog.ts'
import { useFreshCatalogContext } from '../context/fresh-catalog-context.tsx'

export function FreshCatalogWorkspace() {
  const { t } = useTranslation()
  const { result, scan, view, search, shiftPage } = useFreshCatalogContext()
  const [draft, setDraft] = useState('')
  const progress = scan.isPending ? t('freshBusy')
    : scan.data ? t('freshScanResult', { count: scan.data.files }) : ''
  const failure = scan.error?.message === 'source_exists'
    ? t('freshAlreadyAdded') : t('freshScanError')
  return <main className="mx-auto min-h-screen max-w-5xl px-6 py-6">
    <header className="flex flex-wrap items-center justify-between gap-4 border-b pb-4">
      <div>
        <h1 className="text-xl font-semibold">{t('appTitle')}</h1>
        <p className="text-sm text-muted-foreground">{t('freshOffline')}</p>
      </div>
      <Button type="button" disabled={scan.isPending} onClick={() => scan.mutate(undefined, {
        onSuccess: receipt => { if (receipt) setDraft('') },
      })}><FolderPlus aria-hidden="true" />{t('freshAddDrive')}</Button>
    </header>
    <div className="flex flex-wrap items-end justify-between gap-4 py-4">
      <form className="flex w-full max-w-lg gap-2" onSubmit={event => {
        event.preventDefault()
        search(draft)
      }}>
        <Input type="search" aria-label={t('freshSearch')} placeholder={t('freshSearch')}
          value={draft} maxLength={64} disabled={scan.isPending}
          onChange={event => setDraft(event.target.value)} />
        <Button variant="outline" disabled={scan.isPending}>{t('search')}</Button>
      </form>
    </div>
    <p role="status" className="text-sm text-muted-foreground">{progress || (result.isPending ? t('freshLoading') : '')}</p>
    {scan.isError && <p role="alert" className="my-2 text-sm text-destructive">{failure}</p>}
    {result.isError && <div role="alert" className="my-3 flex items-center gap-3 text-sm">
      <span>{t('freshReadError')}</span><Button type="button" variant="outline" onClick={() => void result.refetch()}>{t('retry')}</Button>
    </div>}
    {result.data && result.data.rows.length === 0 && <p className="mt-6 rounded-lg border bg-card p-6 text-sm">
      {t(result.data.hasStore ? 'freshNoResults' : 'freshStart')}
    </p>}
    {result.data && result.data.rows.length > 0 && <div className="mt-4 overflow-x-auto rounded-lg border bg-card">
      <table aria-label={t('freshSavedFiles')} className="w-full table-fixed text-left text-sm">
        <thead className="border-b bg-muted"><tr>
          <th scope="col" className="w-2/5 p-3">{t('freshTitle')}</th>
          <th scope="col" className="w-1/5 p-3">{t('drive')}</th>
          <th scope="col" className="p-3">{t('organizedPath')}</th>
        </tr></thead>
        <tbody>{result.data.rows.map(row => <tr key={JSON.stringify([row.sourceId, row.relativePath])} className="border-b last:border-b-0">
          <th scope="row" className="break-words p-3 font-medium">{row.title}</th>
          <td className="break-words p-3">{row.drive}</td>
          <td className="break-words p-3 text-muted-foreground">{row.relativePath}</td>
        </tr>)}</tbody>
      </table>
    </div>}
    {(view.offset > 0 || result.data?.hasMore) && <nav aria-label={t('freshSavedFiles')} className="mt-4 flex gap-2">
      <Button type="button" variant="outline" disabled={!view.offset || result.isPending || scan.isPending}
        onClick={() => shiftPage(-1)}>{t('freshPrevious')}</Button>
      <span className="self-center text-sm">{t('freshPage', { page: view.offset / pageSize + 1 })}</span>
      <Button type="button" variant="outline" disabled={!result.data?.hasMore || scan.isPending}
        onClick={() => shiftPage(1)}>{t('freshNext')}</Button>
    </nav>}
  </main>
}

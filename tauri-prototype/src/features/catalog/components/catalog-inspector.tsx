import { useTranslation } from 'react-i18next'
import { Button } from '../../../design_system/ui/button.tsx'
import { Dialog, DialogContent, DialogDescription, DialogTitle, DialogTrigger } from '../../../design_system/ui/dialog.tsx'
import { useCatalogContext } from '../context/catalog-context.tsx'

export function CatalogInspector() {
  const { t } = useTranslation()
  const { selected } = useCatalogContext()

  const fields = selected && <dl className="grid grid-cols-[max-content_1fr] gap-2 text-sm">
    <dt className="text-muted-foreground">{t('creator')}</dt><dd>{selected.creator}</dd>
    <dt className="text-muted-foreground">{t('drive')}</dt><dd>{selected.drive}</dd>
  </dl>

  return <section id="selected-file-inspector" aria-label={t('fileInfo')}
    className="flex h-full min-h-0 flex-col border-t bg-background lg:border-t-0">
    <h2 className="border-b px-4 py-3 text-xs font-semibold text-muted-foreground uppercase">{t('selectedFile')}</h2>
    <div className="min-h-0 flex-1 space-y-2 overflow-auto p-4">
      {selected ? <>
        <h3 className="font-bold">{selected.title}</h3>
        {fields}
      </> : <>
        <h3 className="font-bold">{t('selectFile')}</h3>
        <p className="text-sm text-muted-foreground">{t('inspectHint')}</p>
      </>}
    </div>
    <div className="grid gap-1 p-4">
      <Button type="button" size="sm" variant="outline" disabled>{t('copyFolder')}</Button>
      {selected ? <Dialog>
        <DialogTrigger asChild><Button type="button" size="sm" variant="outline">{t('fileInfo')}…</Button></DialogTrigger>
        <DialogContent>
          <DialogTitle>{selected.title}</DialogTitle>
          <DialogDescription>{t('readOnly')}</DialogDescription>
          {fields}
        </DialogContent>
      </Dialog> : <Button type="button" size="sm" variant="outline" disabled>{t('fileInfo')}…</Button>}
      <Button type="button" size="sm" variant="outline" disabled>{t('lookOnline')}</Button>
      <Button type="button" size="sm" variant="outline" disabled>{t('trashFile')}</Button>
    </div>
  </section>
}

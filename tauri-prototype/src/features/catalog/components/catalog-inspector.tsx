import { useTranslation } from 'react-i18next'
import { Button } from '../../../design_system/ui/button.tsx'
import { Dialog, DialogContent, DialogDescription, DialogTitle, DialogTrigger } from '../../../design_system/ui/dialog.tsx'
import { useCatalogContext } from '../context/catalog-context.tsx'

export function CatalogInspector() {
  const { t } = useTranslation()
  const { selected, selectedEpisode } = useCatalogContext()
  const title = selectedEpisode?.title ?? selected?.title

  const fields = selected && <dl className="grid grid-cols-[minmax(0,2fr)_minmax(0,3fr)] gap-x-3 gap-y-1.5 text-sm [&_dd]:break-words">
    <dt className="text-muted-foreground">{t('creator')}</dt><dd>{selected.creator}</dd>
    <dt className="text-muted-foreground">{t('drive')}</dt><dd>{selectedEpisode?.drive ?? selected.drive}</dd>
    {selectedEpisode && <>
      <dt className="text-muted-foreground">{t('season')}</dt><dd>{selectedEpisode.season}</dd>
      <dt className="text-muted-foreground">{t('episode')}</dt><dd>{selectedEpisode.number}</dd>
      <dt className="text-muted-foreground">{t('duration')}</dt>
      <dd>{t('minutesValue', { minutes: selectedEpisode.durationMinutes })}</dd>
      <dt className="text-muted-foreground">{t('technicalDetails')}</dt>
      <dd>{selectedEpisode.resolution} · {selectedEpisode.codec}</dd>
    </>}
  </dl>

  return <section id="selected-file-inspector" aria-label={t('fileInfo')}
    className="flex h-full min-h-0 flex-col border-t border-library-divider bg-library-inspector lg:border-t-0">
    <h2 className="px-3 pt-3 pb-2 text-xs font-bold uppercase text-muted-foreground">{t('selectedFile')}</h2>
    <div className="min-h-0 flex-1 space-y-2 overflow-auto px-3 pb-4 pt-2">
      {selected ? <>
        <h3 className="text-lg font-semibold leading-snug tracking-tight">{title}</h3>
        {fields}
        {selectedEpisode && <p className="text-sm text-muted-foreground">{selectedEpisode.overview}</p>}
      </> : <>
        <h3 className="pt-[33px] text-xl font-bold leading-6">{t('selectFile')}</h3>
        <p className="text-sm">{t('inspectHint')}</p>
      </>}
    </div>
    <div className="grid gap-1.5 px-3 pb-3.5 pt-2">
      <Button type="button" size="sm" variant="outline" className="h-7 border-border text-muted-foreground shadow-none disabled:opacity-85" disabled>{t('copyFolder')}</Button>
      {selected ? <Dialog>
        <DialogTrigger asChild><Button type="button" size="sm" variant="outline" className="h-7 border-border bg-card shadow-none">{t('fileInfo')}…</Button></DialogTrigger>
        <DialogContent>
          <DialogTitle>{title}</DialogTitle>
          <DialogDescription>{t('readOnly')}</DialogDescription>
          {fields}
          {selectedEpisode && <p className="text-sm text-muted-foreground">{selectedEpisode.overview}</p>}
        </DialogContent>
      </Dialog> : <Button type="button" size="sm" variant="outline" className="h-7 border-border text-muted-foreground shadow-none disabled:opacity-85" disabled>{t('fileInfo')}…</Button>}
      <Button type="button" size="sm" variant="outline" className="h-7 border-border text-muted-foreground shadow-none disabled:opacity-85" disabled>{t('lookOnline')}</Button>
      <Button type="button" size="sm" variant="outline" className="h-7 border-border text-muted-foreground shadow-none disabled:opacity-85" disabled>{t('trashFile')}</Button>
    </div>
  </section>
}

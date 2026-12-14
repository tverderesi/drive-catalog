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
    className="flex h-full min-h-0 flex-col border-t border-border/75 bg-background lg:border-t-0">
    <h2 className="px-4 pt-4 pb-2 text-xs font-medium text-muted-foreground">{t('selectedFile')}</h2>
    <div className="min-h-0 flex-1 space-y-3 overflow-auto px-4 pb-4">
      {selected ? <>
        <h3 className="text-lg font-semibold leading-snug tracking-tight">{title}</h3>
        {fields}
        {selectedEpisode && <p className="text-sm text-muted-foreground">{selectedEpisode.overview}</p>}
      </> : <>
        <h3 className="font-bold">{t('selectFile')}</h3>
        <p className="text-sm text-muted-foreground">{t('inspectHint')}</p>
      </>}
    </div>
    <div className="grid gap-1 border-t border-border/70 px-3 py-3">
      <Button type="button" size="sm" variant="ghost" className="justify-start text-muted-foreground" disabled>{t('copyFolder')}</Button>
      {selected ? <Dialog>
        <DialogTrigger asChild><Button type="button" size="sm" variant="outline" className="justify-start border-border bg-card shadow-none">{t('fileInfo')}…</Button></DialogTrigger>
        <DialogContent>
          <DialogTitle>{title}</DialogTitle>
          <DialogDescription>{t('readOnly')}</DialogDescription>
          {fields}
          {selectedEpisode && <p className="text-sm text-muted-foreground">{selectedEpisode.overview}</p>}
        </DialogContent>
      </Dialog> : <Button type="button" size="sm" variant="ghost" className="justify-start text-muted-foreground" disabled>{t('fileInfo')}…</Button>}
      <Button type="button" size="sm" variant="ghost" className="justify-start text-muted-foreground" disabled>{t('lookOnline')}</Button>
      <Button type="button" size="sm" variant="ghost" className="justify-start text-muted-foreground" disabled>{t('trashFile')}</Button>
    </div>
  </section>
}

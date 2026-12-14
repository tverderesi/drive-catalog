import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Button } from '../../../design_system/ui/button.tsx'
import { Label } from '../../../design_system/ui/label.tsx'
import { NativeSelect, NativeSelectOption } from '../../../design_system/ui/native-select.tsx'
import { useCatalogContext } from '../context/catalog-context.tsx'
import { episodeKey, seasonNumbers, type CatalogEntry } from '../entities/catalog.ts'

export function CatalogEpisodeList({ show }: { show: Extract<CatalogEntry, { kind: 'show' }> }) {
  const { t } = useTranslation()
  const { selectedEpisode, setEpisodeSelection } = useCatalogContext()
  const [season, setSeason] = useState<number>()
  const seasons = seasonNumbers(show.episodes)
  const rows = show.episodes.filter(row => !season || row.season === season)
    .sort((left, right) => left.season - right.season || left.number - right.number)
  return <section aria-label={t('episodesFor', { title: show.title })} className="space-y-3 rounded-lg border bg-background p-3">
    <header className="flex flex-wrap items-center justify-between gap-2">
      <h2 className="font-bold">{show.title}</h2>
      <Label htmlFor="episode-season" className="sr-only">{t('season')}</Label>
      <NativeSelect id="episode-season" size="sm" value={season ?? ''} onChange={event => {
        setSeason(event.target.value ? Number(event.target.value) : undefined)
        setEpisodeSelection(undefined)
      }}>
        <NativeSelectOption value="">{t('allSeasons')}</NativeSelectOption>
        {seasons.map(season => <NativeSelectOption key={season} value={season}>
          {t('seasonNumber', { season })}
        </NativeSelectOption>)}
      </NativeSelect>
    </header>
    <ul className="grid gap-1" aria-label={t('episodeList')}>
      {rows.map(row => <li key={episodeKey(row)}>
        <Button type="button" variant="ghost" className="h-auto w-full flex-wrap justify-start text-start aria-pressed:bg-secondary"
          aria-pressed={selectedEpisode ? episodeKey(selectedEpisode) === episodeKey(row) : false}
          onClick={() => setEpisodeSelection(episodeKey(row))}>
          <span className="font-mono text-xs text-muted-foreground">
            {t('episodeCode', { season: String(row.season).padStart(2, '0'), episode: String(row.number).padStart(2, '0') })}
          </span>
          <strong>{row.title}</strong>
          <span className="ms-auto text-xs text-muted-foreground">{row.codec} · {row.resolution} · {row.drive}</span>
        </Button>
      </li>)}
    </ul>
  </section>
}

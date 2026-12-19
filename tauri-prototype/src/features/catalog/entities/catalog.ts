import { z } from 'zod'

const episode = z.object({
  season: z.number().int().positive(),
  number: z.number().int().positive(),
  title: z.string().trim().min(1),
  drive: z.string().min(1),
  durationMinutes: z.number().int().positive(),
  resolution: z.string().min(1),
  codec: z.string().min(1),
  overview: z.string().min(1),
}).strict()

const metadata = z.object({
  id: z.string().min(1),
  title: z.string().trim().min(1),
  year: z.number().int().min(1888).max(2200),
  creator: z.string().min(1),
  drive: z.string().min(1),
  palette: z.enum(['violet', 'blue', 'amber', 'green']),
}).strict()

const episodes = z.array(episode).min(1).max(2000).refine(
  rows => new Set(rows.map(row => episodeKey(row))).size === rows.length, 'Duplicate season and episode',
)
const item = z.discriminatedUnion('kind', [
  metadata.extend({ kind: z.literal('movie') }),
  metadata.extend({ kind: z.literal('show'), episodes }),
])

export type Episode = z.infer<typeof episode>
export function episodeKey(row: Pick<Episode, 'season' | 'number'>) {
  return row.season + ':' + row.number
}

export function entryDriveLabels(entry: CatalogEntry) {
  const labels = new Set([entry.drive])
  if (entry.kind === 'show') for (const episode of entry.episodes) labels.add(episode.drive)
  return [...labels]
}

export function catalogDriveLabels(items: readonly CatalogEntry[]) {
  return [...new Set(items.flatMap(entryDriveLabels))].sort()
}

export function projectForDrive(items: readonly CatalogEntry[], drive: string): CatalogEntry[] {
  if (!drive) return [...items]
  return items.flatMap<CatalogEntry>(entry => {
    if (entry.kind === 'movie') return entry.drive === drive ? [entry] : []
    const episodes = entry.episodes.filter(episode => episode.drive === drive)
    return episodes.length ? [{ ...entry, drive, episodes }] : []
  })
}

export function seasonNumbers(rows: readonly Episode[]) {
  return [...new Set(rows.map(row => row.season))].sort((a, b) => a - b)
}

export const catalogSchema = z.array(item).max(2000).refine(
  items => new Set(items.map(entry => entry.id)).size === items.length, 'Duplicate catalog ID',
)
export type CatalogEntry = z.infer<typeof item>
export const catalogFilters = ['all', 'movie', 'show'] as const
export type Filter = typeof catalogFilters[number]
export type Sort = 'title' | 'year'
export const catalogViews = ['covers', 'list', 'organized', 'duplicates'] as const
export type CatalogView = typeof catalogViews[number]
export const isCatalogView = (value: string): value is CatalogView => catalogViews.some(view => view === value)
export const isSavedFileView = (view: CatalogView) => view === 'organized' || view === 'duplicates'
export type InspectorDock = 'left' | 'right'

const normalize = (text: string, locale: string) =>
  text.normalize('NFD').replace(/\p{M}/gu, '').toLocaleLowerCase(locale).trim()

export function visibleEntries(items: readonly CatalogEntry[], query: string, filter: Filter, sort: Sort, locale: string) {
  const term = normalize(query, locale)
  const names = new Intl.Collator(locale, { numeric: true, sensitivity: 'base' })
  return items
    .filter(entry => (filter === 'all' || entry.kind === filter) &&
      normalize([entry.title, entry.creator, ...entryDriveLabels(entry), entry.year].join(' '), locale).includes(term))
    .sort((left, right) => (sort === 'year' ? right.year - left.year : 0) ||
      names.compare(left.title, right.title) || left.id.localeCompare(right.id))
}

/** Local title/drive discovery, including explicit location-style questions. */
export function scoreCatalogSearch(query: string, keywords: readonly string[], locale: string): number {
  const term = normalize(query, locale).replace(/^[¿¡]+/u, '')
    .replace(/^(?:where is|where's|where can i find|which drive has|onde esta|em qual unidade esta|donde esta|en que unidad esta)\s+/u, '')
    .replace(/[?!.]+$/u, '').trim()
  if (!term) return 1
  const values = keywords.map(keyword => normalize(keyword, locale))
  if (values.some(value => value === term)) return 1
  if (values.some(value => value.startsWith(term))) return 0.85
  return values.some(value => value.includes(term)) ? 0.6 : 0
}

export const catalogResultDomId = (id: string) => 'catalog-result-' + encodeURIComponent(id)

import { z } from 'zod'
import { organizedRowSchema, type OrganizedFilter } from './organized-inventory.ts'

const duplicateRowSchema = organizedRowSchema.extend({
  matchKey: z.string().min(1).max(1200).regex(/^(?:file|video|episode):[^\p{Cc}]+$/u),
  quality: z.number().int().min(0).max(4320),
})

export const duplicateInventorySchema = z.array(duplicateRowSchema).max(2000).refine(
  rows => new Set(rows.map(row => JSON.stringify([row.drive, row.relativePath]))).size === rows.length,
  'Duplicate saved file row',
)
type DuplicateRow = z.infer<typeof duplicateRowSchema>
const compare = (a: string, b: string) => a < b ? -1 : a > b ? 1 : 0

export function reviewDuplicates(
  rows: readonly DuplicateRow[], search: string, drive: string, category: OrganizedFilter, locale: string,
) {
  const fold = (value: string) => value.normalize('NFD').replace(/\p{M}/gu, '').toLocaleLowerCase(locale).trim()
  const term = fold(search)
  const groups = new Map<string, DuplicateRow[]>()
  for (const row of rows) {
    const group = groups.get(row.matchKey)
    if (group) group.push(row)
    else groups.set(row.matchKey, [row])
  }
  return [...groups.entries()]
    .filter(([, group]) => group.length > 1 && group.some(row =>
      (!drive || row.drive === drive) && (category === 'all' || row.category === category) &&
      (fold(row.relativePath).includes(term) || fold(row.drive).includes(term))))
    .sort(([a], [b]) => compare(a, b))
    .map(([key, group]) => {
      group.sort((a, b) => b.quality - a.quality || compare(a.drive, b.drive) || compare(a.relativePath, b.relativePath))
      const best = group[0]?.quality
      const different = best !== group.at(-1)?.quality
      return {
        key, label: key.slice(key.indexOf(':') + 1).replaceAll('|', ' ').trim(),
        rows: group.map(row => ({ ...row,
          hint: !different || row.quality === 0 ? 'duplicateCompare' as const
            : row.quality === best ? 'duplicateHigherResolution' as const : 'duplicateLowerResolution' as const })),
      }
    })
}

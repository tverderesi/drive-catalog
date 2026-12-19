import { z } from 'zod'

// The saved Tk category order in the Organized view (not localized label order).
export const organizedCategories = ['disc', 'game', 'movie', 'other', 'picture', 'software', 'show'] as const
const relativePath = z.string().min(1).max(1024).refine(
  path => !/[:\\\p{Cc}]/u.test(path) && path.split('/').every(part => part !== '' && part !== '.' && part !== '..'),
  'Expected a normalized relative fixture path',
)
export const organizedRowSchema = z.object({
  category: z.enum(organizedCategories),
  drive: z.string().trim().min(1).max(120),
  relativePath,
  resolution: z.string().trim().min(1).max(24).nullable(),
  sizeBytes: z.number().int().nonnegative(),
}).strict()

export const organizedInventorySchema = z.array(organizedRowSchema).max(2000).refine(
  rows => new Set(rows.map(row => JSON.stringify([row.drive, row.relativePath]))).size === rows.length,
  'Duplicate saved file row',
)
export type OrganizedRow = z.infer<typeof organizedRowSchema>
export type OrganizedCategory = OrganizedRow['category']
export type OrganizedFilter = OrganizedCategory | 'all'
export type OrganizedSortKey = keyof OrganizedRow
export type OrganizedSort = { key: OrganizedSortKey; descending: boolean }

export function filterOrganizedRows(
  rows: readonly OrganizedRow[], search: string, drive: string, category: OrganizedFilter,
  sort: OrganizedSort, locale: string,
) {
  const fold = (value: string) => value.normalize('NFD').replace(/\p{M}/gu, '').toLocaleLowerCase(locale).trim()
  const term = fold(search)
  const compare = new Intl.Collator(locale, { sensitivity: 'base', numeric: true }).compare
  const byCategory = (left: OrganizedRow, right: OrganizedRow) =>
    organizedCategories.indexOf(left.category) - organizedCategories.indexOf(right.category)
  const ordered = (left: OrganizedRow, right: OrganizedRow, key: OrganizedSortKey) => {
    switch (key) {
      case 'category': return byCategory(left, right)
      case 'sizeBytes': return left.sizeBytes - right.sizeBytes
      case 'resolution': return compare(left.resolution ?? '', right.resolution ?? '')
      default: return compare(left[key], right[key])
    }
  }
  return rows.filter(row => (!drive || row.drive === drive) && (category === 'all' || row.category === category) &&
      (fold(row.relativePath).includes(term) || fold(row.drive).includes(term)))
    .sort((left, right) => (sort.descending ? -1 : 1) * ordered(left, right, sort.key) ||
      byCategory(left, right) || compare(left.drive, right.drive) || compare(left.relativePath, right.relativePath))
}

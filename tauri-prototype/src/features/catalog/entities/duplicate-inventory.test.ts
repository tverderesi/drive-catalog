import assert from 'node:assert/strict'
import { test } from 'node:test'
import fixture from '../../../../fixtures/duplicate-inventory.json' with { type: 'json' }
import { duplicateInventorySchema, reviewDuplicates } from './duplicate-inventory.ts'

const rows = duplicateInventorySchema.parse(fixture)

test('matching one member retains the whole Tk group across saved drives', () => {
  const before = JSON.stringify(rows)
  const groups = reviewDuplicates(rows, '720p', 'ARCHIVE_02', 'movie', 'en')
  assert.equal(groups.length, 1)
  assert.deepEqual(groups[0]?.rows.map(row => [row.drive, row.hint]), [
    ['ARCHIVE_01', 'duplicateHigherResolution'], ['ARCHIVE_02', 'duplicateLowerResolution'],
  ])
  assert.equal(JSON.stringify(rows), before)
  assert.deepEqual(reviewDuplicates(rows, '720p', 'ARCHIVE_01', 'movie', 'en'), [], 'filters must match the same member')
})

test('editions and episodes remain distinct and equal scores never prefer a copy', () => {
  const all = reviewDuplicates(rows, '', '', 'all', 'en')
  assert.deepEqual(all.map(g => g.rows.length), [2, 2, 2])
  const episodes = reviewDuplicates(rows, 'caldera', '', 'show', 'en')
  assert.equal(episodes.length, 1)
  assert.equal(episodes[0]?.rows.every(row => row.relativePath.includes('S01E01') && row.hint === 'duplicateCompare'), true)
  assert.deepEqual(reviewDuplicates(rows, 'director cut', '', 'all', 'en'), [])
  assert.deepEqual(reviewDuplicates(rows, '720p', '', 'picture', 'en'), [])
})

test('boundary rejects unsafe paths, duplicate identities and unexpected fields', () => {
  const first = rows[0]!
  for (const candidates of [
    [first, first], [{ ...first, relativePath: '/mounted/media' }],
    [{ ...first, root: '/mounted' }], [{ ...first, quality: -1 }], [{ ...first, matchKey: '' }],
  ]) assert.equal(duplicateInventorySchema.safeParse(candidates).success, false)
})

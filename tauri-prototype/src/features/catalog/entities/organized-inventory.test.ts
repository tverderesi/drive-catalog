import assert from 'node:assert/strict'
import { test } from 'node:test'
import fixture from '../../../../fixtures/organized-inventory.json' with { type: 'json' }
import { filterOrganizedRows, organizedInventorySchema } from './organized-inventory.ts'

test('accepts only distinct bounded fictional relative file rows', () => {
  const rows = organizedInventorySchema.parse(fixture)
  assert.equal(rows.length, 8)
  const [row] = rows
  assert.ok(row)
  for (const relativePath of ['/root/file', '../file', 'a/../file', 'a//file', 'C:/file', 'a\\file']) {
    assert.equal(organizedInventorySchema.safeParse([{ ...row, relativePath }]).success, false)
  }
  assert.equal(organizedInventorySchema.safeParse([row, row]).success, false)
  assert.equal(organizedInventorySchema.safeParse([{ ...row, sizeBytes: -1 }]).success, false)
  assert.equal(organizedInventorySchema.safeParse([{ ...row, mount: '/tmp' }]).success, false)
  assert.equal(organizedInventorySchema.safeParse([{ ...row, category: 'music' }]).success, false)
})

test('filters fictional catalog rows by offline drive, category and path, and sorts numerically without mutation', () => {
  const rows = organizedInventorySchema.parse(fixture)
  const before = structuredClone(rows)
  const sort = { key: 'sizeBytes', descending: true } as const
  assert.deepEqual(filterOrganizedRows(rows, 'station', 'ARCHIVE_02', 'show', sort, 'en').map(row => row.drive), ['ARCHIVE_02'])
  const episodes = filterOrganizedRows(rows, '', '', 'show', sort, 'en')
  assert.ok(episodes[0]!.relativePath.includes('S01E01'))
  assert.ok(episodes[1]!.relativePath.includes('S01E02'))
  assert.equal(filterOrganizedRows(rows, 'absent', '', 'all', sort, 'en').length, 0)
  assert.deepEqual(rows, before)
})

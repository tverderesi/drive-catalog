import assert from 'node:assert/strict'
import test from 'node:test'
import { readFileSync } from 'node:fs'
import { catalogSchema, scoreCatalogSearch, visibleEntries } from './catalog.ts'

const fixture = JSON.parse(readFileSync(new URL('../../../../fixtures/catalog.json', import.meta.url), 'utf8'))
const entries = catalogSchema.parse(fixture)

test('rejects duplicate IDs and any unapproved path field', () => {
  assert.equal(catalogSchema.safeParse([entries[0], entries[0]]).success, false)
  assert.equal(catalogSchema.safeParse([{ ...entries[0], path: '/not-in-contract' }]).success, false)
})

test('searches offline drive labels and creator names without mutating the fixture', () => {
  const order = entries.map(entry => entry.id)
  assert.deepEqual(visibleEntries(entries, '  archive_01 ', 'movie', 'year', 'en').map(entry => entry.id),
    ['night-bus', 'blue-hour'])
  assert.deepEqual(visibleEntries(entries, 'réis', 'all', 'title', 'pt-BR').map(entry => entry.id), ['blue-hour'])
  assert.deepEqual(entries.map(entry => entry.id), order)
})

test('Ask Catalog matches offline location queries in all three interface languages', () => {
  const candidate = ['Night Bus', 'L. Okafor', 'ARCHIVE_01', '2025']
  assert.equal(scoreCatalogSearch('Where is Night Bus?', candidate, 'en'), 1)
  assert.equal(scoreCatalogSearch('Onde está Night Bus?', candidate, 'pt-BR'), 1)
  assert.equal(scoreCatalogSearch('¿Dónde está Night Bus?', candidate, 'es'), 1)
  assert.equal(scoreCatalogSearch('archive_01', candidate, 'en'), 1)
  assert.equal(scoreCatalogSearch('another film', candidate, 'en'), 0)
})

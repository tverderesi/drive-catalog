import assert from 'node:assert/strict'
import test from 'node:test'
import { readFileSync } from 'node:fs'
import { catalogSchema, entryDriveLabels, projectForDrive, scoreCatalogSearch, seasonNumbers, visibleEntries } from './catalog.ts'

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

test('a grouped show remains visible on an episode drive and counts only those episodes', () => {
  const projected = projectForDrive(entries, 'ARCHIVE_02').find(e => e.id === 'caldera')
  assert.ok(projected?.kind === 'show')
  assert.deepEqual(projected.episodes.map(episode => episode.title), ['The Quiet Shift'])
  assert.deepEqual(seasonNumbers(projected.episodes), [1])
  const show = entries.find(e => e.id === 'caldera')
  assert.ok(show?.kind === 'show')
  assert.equal(catalogSchema.safeParse([{...show, episodes: [show.episodes[0], show.episodes[0]]}]).success, false)
})

test('finds shows by distinct episode drive labels and respects an explicit drive projection', () => {
  const show = entries.find(entry => entry.id === 'caldera')
  assert.ok(show?.kind === 'show')
  const drives = entryDriveLabels(show)
  assert.deepEqual(drives, [...new Set([show.drive, ...show.episodes.map(episode => episode.drive)])])
  const otherDrive = drives.find(drive => drive !== show.drive)
  assert.ok(otherDrive)
  assert.deepEqual(visibleEntries([show], otherDrive.toLowerCase(), 'show', 'title', 'en'), [show])
  assert.deepEqual(visibleEntries(projectForDrive([show], show.drive), otherDrive, 'show', 'title', 'en'), [])
  assert.equal(scoreCatalogSearch('Which drive has ' + otherDrive + '?', drives, 'en'), 1)
})

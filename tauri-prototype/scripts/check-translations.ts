import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
const languages = ['en', 'es', 'pt-BR']
const catalogs = languages.map(language => JSON.parse(
  readFileSync(new URL('../src/locales/' + language + '.json', import.meta.url), 'utf8'),
) as Record<string, string>)
const keys = Object.keys(catalogs[0]!)
assert.deepEqual(keys, [...keys].sort())
for (const catalog of catalogs) {
  assert.deepEqual(Object.keys(catalog), keys)
  for (const key of keys) {
    const value = catalog[key]!
    assert.ok(value.trim(), key)
    const placeholders = (text: string) => [...text.matchAll(/{{\s*(\w+)\s*}}/g)].map(match => match[1]).sort()
    assert.deepEqual(placeholders(value), placeholders(catalogs[0]![key]!), key)
  }
}

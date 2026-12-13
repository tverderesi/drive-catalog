import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import test from 'node:test'

const css = readFileSync(new URL('./theme.css', import.meta.url), 'utf8')
function brightness(token: string) {
  const hex = css.match(new RegExp('--' + token + ': #([0-9a-f]{6});', 'i'))?.[1]
  assert.ok(hex, 'Missing design token ' + token)
  const [r, g, b] = [0, 2, 4].map(i => {
    const x = Number.parseInt(hex.slice(i, i + 2), 16) / 255
    return x <= .04045 ? x / 12.92 : Math.pow((x + .055) / 1.055, 2.4)
  })
  return .2126 * r! + .7152 * g! + .0722 * b!
}
function contrast(first: string, second: string) {
  const values = [brightness(first), brightness(second)].sort((a, b) => b - a)
  return (values[0]! + .05) / (values[1]! + .05)
}
test('default text pairs and focus token meet the contrast floor', () => {
  assert.ok(contrast('foreground', 'background') >= 4.5)
  assert.ok(contrast('foreground', 'card') >= 4.5)
  assert.ok(contrast('muted-foreground', 'background') >= 4.5)
  assert.ok(contrast('primary-foreground', 'primary') >= 4.5)
  assert.ok(contrast('ring', 'background') >= 3)
  assert.ok(contrast('ring', 'card') >= 3)
})

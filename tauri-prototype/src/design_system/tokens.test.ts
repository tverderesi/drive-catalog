import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import test from 'node:test'

const css = readFileSync(new URL('./theme.css', import.meta.url), 'utf8')
function brightness(palette: string, token: string) {
  const hex = palette.match(new RegExp('--' + token + ': #([0-9a-f]{6});', 'i'))?.[1]
  assert.ok(hex, 'Missing design token ' + token)
  const [r, g, b] = [0, 2, 4].map(i => {
    const x = Number.parseInt(hex.slice(i, i + 2), 16) / 255
    return x <= .04045 ? x / 12.92 : Math.pow((x + .055) / 1.055, 2.4)
  })
  return .2126 * r! + .7152 * g! + .0722 * b!
}
function contrast(palette: string, first: string, second: string) {
  const values = [brightness(palette, first), brightness(palette, second)].sort((a, b) => b - a)
  return (values[0]! + .05) / (values[1]! + .05)
}
for (const mode of ['light', 'dark'] as const) {
  test(mode + ' text, selection and focus meet the contrast floor', () => {
    const source = mode === 'dark' ? css.split(':root[data-theme="dark"]')[1]?.replace(/^\s*\{/, ':root {') : css
    const palette = source?.match(/:root\s*\{([^}]+)\}/)?.[1]
    assert.ok(palette, 'Missing ' + mode + ' palette')
    for (const [text, surface] of [
      ['foreground', 'background'], ['foreground', 'card'], ['foreground', 'secondary'],
      ['foreground', 'library-rail-surface'], ['foreground', 'library-inspector-surface'],
      ['muted-foreground', 'background'], ['muted-foreground', 'card'], ['muted-foreground', 'secondary'],
      ['muted-foreground', 'library-rail-surface'], ['muted-foreground', 'library-inspector-surface'],
      ['muted-foreground', 'library-footer-surface'], ['primary-foreground', 'primary'],
    ] as const) assert.ok(contrast(palette, text, surface) >= 4.5, mode + ': ' + text + '/' + surface)
    for (const surface of ['background', 'card', 'secondary']) {
      assert.ok(contrast(palette, 'ring', surface) >= 3, mode + ': focus/' + surface)
    }
  })
}

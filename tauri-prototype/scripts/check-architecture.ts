import assert from 'node:assert/strict'
import { readFileSync, readdirSync } from 'node:fs'
import { dirname, join, relative, resolve, sep } from 'node:path'
import ts from 'typescript'

const root = resolve('src')
const layers: Record<string, readonly string[]> = {
  components: ['context', 'entities'],
  context: ['hooks', 'entities'],
  entities: [],
  hooks: ['services', 'entities'],
  pages: ['components', 'context'],
  services: ['entities'],
}
const inspect = (dir: string): string[] => readdirSync(dir, { withFileTypes: true }).flatMap(entry => {
  const path = join(dir, entry.name)
  if (entry.isDirectory()) return inspect(path)
  assert.ok(!(entry.name.endsWith('.css') && relative(root, path).startsWith('features' + sep)),
    'Keep styles in the design system, not a feature stylesheet')
  return /\.tsx?$/.test(entry.name) ? [path] : []
})
const edges = new Map<string, string[]>()
for (const path of inspect(root)) {
  const from = relative(root, path).split(sep)
  const imports = ts.preProcessFile(readFileSync(path, 'utf8'), true, true).importedFiles
  const links = imports.map(entry => entry.fileName).filter(spec => spec.startsWith('.'))
    .map(spec => resolve(dirname(path), spec)).filter(target => /\.tsx?$/.test(target))
  edges.set(path, links)
  for (const target of links) {
    const to = relative(root, target).split(sep)
    if (from[0] === 'features' && to[0] === 'features') {
      const layer = from[2]!
      assert.equal(from[1], to[1], 'Cross-feature private dependency')
      assert.ok(to[2] === layer || layers[layer]?.includes(to[2]!), from.join('/') + ' -> ' + to.join('/'))
    }
    if (from[0] === 'shared') assert.notEqual(to[0], 'features')
    if (from[0] === 'design_system') {
      assert.equal(to[0], 'design_system', 'The design system cannot import feature or transport code')
    }
  }
}
const checked = new Set<string>()
function visit(path: string, open = new Set<string>()) {
  assert.ok(!open.has(path), 'Circular dependency at ' + relative(root, path))
  if (checked.has(path)) return
  open.add(path)
  for (const dependency of edges.get(path) ?? []) visit(dependency, open)
  open.delete(path)
  checked.add(path)
}
for (const path of edges.keys()) visit(path)

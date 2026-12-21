import { expect, test } from '@playwright/test'

test('desktop entry starts empty and browses a saved scan after reload', async ({ page }) => {
  // Simulate the native IPC boundary in Chromium, not the OS dialog or SQLite.
  await page.addInitScript(() => {
    const key = 'fresh-catalog-ipc-fixture'
    const rows = [
      { sourceId: 1, drive: 'Fictional drive', relativePath: 'Paper Moon.mkv', title: 'Paper Moon', kind: 'video', sizeBytes: 5 },
      { sourceId: 1, drive: 'Fictional drive', relativePath: 'North Star S01E02.mp4', title: 'North Star', kind: 'episode', sizeBytes: 9 },
    ]
    Object.defineProperty(window, 'isTauri', { value: true })
    Object.defineProperty(window, '__TAURI_INTERNALS__', { value: {
      invoke: async (command: string, args?: { query?: string; offset?: number }) => {
        if (command === 'browse_fresh_catalog') {
          const hasStore = localStorage.getItem(key) !== null
          const query = args?.query?.toLowerCase() ?? ''
          return { hasStore, hasMore: false, rows: hasStore ? rows.filter(row => row.title.toLowerCase().includes(query)) : [] }
        }
        if (command === 'choose_and_scan_fresh_catalog') {
          if (args && Object.keys(args).length) throw new Error('The webview may not supply a source path')
          if (sessionStorage.getItem('cancelled') === null) {
            sessionStorage.setItem('cancelled', 'true')
            return null
          }
          if (localStorage.getItem(key)) throw 'source_exists'
          localStorage.setItem(key, 'saved')
          return { sourceId: 1, files: rows.length }
        }
        throw new Error(`Unexpected desktop command: ${command}`)
      },
    } })
  })

  await page.goto('/')
  const add = page.getByRole('button', { name: 'Add Drive…' })
  await expect(page.getByText('Your catalog is empty.', { exact: false })).toBeVisible()
  await expect(page.getByRole('table')).toHaveCount(0)
  await add.click() // Cancel must neither write a catalog nor show an error.
  await expect(add).toBeEnabled()
  await expect(page.getByText('Your catalog is empty.', { exact: false })).toBeVisible()
  await expect(page.getByRole('alert')).toHaveCount(0)
  await add.click()
  await expect(page.getByRole('table', { name: 'Saved files' })).toBeVisible()
  await expect(page.getByRole('status')).toHaveText('Saved 2 files.')
  await expect(page.getByRole('rowheader', { name: 'Paper Moon' })).toBeVisible()
  await add.click()
  await expect(page.getByRole('alert')).toHaveText('That folder is already in the catalog.')

  await page.reload()
  await expect(page.getByRole('rowheader', { name: 'North Star' })).toBeVisible()
  const search = page.getByRole('searchbox')
  await search.fill('paper moon')
  await search.press('Enter')
  await expect(page.getByRole('rowheader', { name: 'Paper Moon' })).toBeVisible()
  await expect(page.getByRole('rowheader', { name: 'North Star' })).toHaveCount(0)
  await search.fill('something absent')
  await search.press('Enter')
  await expect(page.getByText('No saved files match this search.')).toBeVisible()
})

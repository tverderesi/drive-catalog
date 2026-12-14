import { expect, test } from '@playwright/test'

test('capture real fixture screens for visual review', async ({ page }, testInfo) => {
  await page.setViewportSize({ width: 1280, height: 900 })
  await page.goto('/')
  const covers = page.getByRole('list', { name: 'Cover grid' })
  await expect(covers.getByRole('button')).toHaveCount(8)
  const posters = covers.locator('img[alt=""]')
  await expect(posters).toHaveCount(8)
  await expect.poll(() => posters.evaluateAll(images => images.every(
    img => img instanceof HTMLImageElement && img.complete && img.naturalWidth === 122,
  ))).toBe(true)
  expect(await posters.evaluateAll(images => new Set(images.map(img => img.getAttribute('src'))).size)).toBe(8)
  await covers.getByRole('button', { name: /Night Bus/ }).click()
  await expect(page.getByRole('region', { name: 'File Info' })).toContainText('Night Bus')
  await page.screenshot({ path: testInfo.outputPath('snapshot-cover-grid.png'), fullPage: true, animations: 'disabled' })

  await covers.getByRole('button', { name: /Caldera Station/ }).click()
  const episodes = page.getByRole('region', { name: 'Episodes for Caldera Station' })
  await episodes.getByLabel('Season').selectOption('2')
  await episodes.getByRole('button', { name: /After the Ash/ }).click()
  await expect(page.getByRole('region', { name: 'File Info' })).toContainText('After the Ash')
  await page.screenshot({ path: testInfo.outputPath('snapshot-episode-inspector.png'), fullPage: true, animations: 'disabled' })

  await page.goto('/design-system')
  await expect(page.getByRole('heading', { name: 'Drive Catalog design system' })).toBeVisible()
  await expect(page.getByRole('group', { name: 'Cover placeholder variants' })).toBeVisible()
  await page.screenshot({ path: testInfo.outputPath('snapshot-kitchen-sink.png'), fullPage: true, animations: 'disabled' })
})

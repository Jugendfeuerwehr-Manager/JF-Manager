import { readFileSync } from 'node:fs'
import { expect, test } from '@playwright/test'
import { sessionFile } from './demo'

test.use({ storageState: sessionFile('admin') })

test('Auswertung vergleicht mit dem Vorjahr und führt bis zum Dienst', async ({ page }) => {
  await page.goto('/servicebook/report')
  await expect(page.getByRole('heading', { name: 'Teilnahme je Monat' })).toBeVisible()
  await expect(page.getByText(/(mehr|weniger|wie) (als )?im Vorjahr/).first()).toBeVisible()
  await expect(page.getByRole('rowheader', { name: 'Feuerwehrhaus Musterstadt' })).toBeVisible()

  await page.getByRole('tab', { name: 'Wer war wann da' }).click()
  await expect(page.getByRole('region', { name: /^Raster/ }).first()).toBeVisible()
  await page.locator('td[data-person]').filter({ has: page.locator('.mark') }).first().click()
  await expect(page.getByRole('status').filter({ hasText: /anwesend|entschuldigt|gefehlt/ })).toBeVisible()

  await page.reload()
  await expect(page.getByRole('tab', { name: 'Wer war wann da' })).toHaveAttribute('aria-selected', 'true')
  await page.getByRole('tab', { name: 'Dienste' }).click()
  await page.getByRole('rowheader').getByRole('link').first().click()
  await expect(page).toHaveURL(/\/servicebook\/\d+/)
})

test('PDF hat eine Vorschau und lässt sich herunterladen', async ({ page }) => {
  await page.goto('/servicebook/report?range=lastyear')
  await page.getByRole('button', { name: 'PDF erstellen' }).click()
  const sheet = page.getByRole('dialog', { name: 'PDF erstellen' })
  await expect(sheet.getByText(/^\d+ Seiten$/)).toBeVisible({ timeout: 30_000 })
  const download = page.waitForEvent('download')
  await sheet.getByRole('button', { name: 'Herunterladen' }).click()
  const file = await download
  expect(file.suggestedFilename()).toBe(`Anwesenheit ${new Date().getFullYear() - 1}.pdf`)
  expect(readFileSync(await file.path()).subarray(0, 5).toString()).toBe('%PDF-')
})

test('Excel-Datei enthält die Auswertung', async ({ page }) => {
  await page.goto('/servicebook/report')
  const download = page.waitForEvent('download')
  await page.getByRole('button', { name: 'Excel' }).click()
  expect((await download).suggestedFilename()).toMatch(/^Anwesenheit .*\.xlsx$/)
})

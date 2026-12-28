import { expect, test } from '@playwright/test'
import { sessionFile } from './demo'

test.use({ storageState: sessionFile('jugendwart') })

test('Auswertung passt auf das Handy und zeigt eine Person', async ({ page }) => {
  await page.goto('/servicebook/report')
  await expect(page.getByRole('heading', { name: 'Teilnahme je Monat' })).toBeVisible()
  for (const name of ['Überblick', 'Wer war wann da', 'Dienste', 'Personen']) {
    await page.getByRole('tab', { name }).click()
    // A page that is too wide also widens the window of a phone, so compare with the device.
    const width = await page.evaluate(() => document.documentElement.scrollWidth)
    expect(width, name).toBeLessThanOrEqual(page.viewportSize()!.width)
  }
  await page.getByRole('tabpanel').getByRole('listitem').getByRole('button').first().click()
  const sheet = page.getByRole('dialog')
  await expect(sheet.getByText('Teilnahmequote')).toBeVisible()
  await expect(sheet.getByRole('button', { name: 'Nachweis als PDF' })).toBeVisible()
})

test('Folien für den Jahresbericht gibt es neben dem PDF', async ({ page }) => {
  await page.goto('/servicebook/report?range=lastyear')
  await expect(page.getByRole('button', { name: 'PDF erstellen' })).toBeVisible()
  await page.getByRole('button', { name: 'Folien (PowerPoint)' }).click()
  const sheet = page.getByRole('dialog', { name: 'Folien für den Jahresbericht' })
  const year = String(new Date().getFullYear() - 1)
  await expect(sheet.getByLabel('Berichtsjahr')).toHaveValue(year)
  const download = page.waitForEvent('download')
  await sheet.getByRole('button', { name: 'Herunterladen' }).click()
  expect((await download).suggestedFilename()).toBe(`Jahresbericht ${year}.pptx`)
  await expect(sheet).toBeHidden()
})

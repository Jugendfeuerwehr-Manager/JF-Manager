import { readFileSync } from 'node:fs'
import { expect, test } from '@playwright/test'
import { sessionFile } from './demo'

test.use({ storageState: sessionFile('jugendwart') })

test('Folien für den Jahresbericht lassen sich herunterladen', async ({ page }) => {
  await page.goto('/mitglieder/jahresmeldung')
  await expect(page.getByText('Die Jahresmeldung ist plausibel.')).toBeVisible()
  const year = await page.getByLabel('Berichtsjahr', { exact: true }).inputValue()
  const download = page.waitForEvent('download')
  await page.getByRole('button', { name: 'Folien (PowerPoint)' }).click()
  const file = await download
  expect(file.suggestedFilename()).toBe(`Jahresbericht ${year}.pptx`)
  expect(readFileSync(await file.path()).subarray(0, 2).toString()).toBe('PK')
})

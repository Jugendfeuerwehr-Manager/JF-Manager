import { readFileSync } from 'node:fs'
import { expect, test } from '@playwright/test'
import { sessionFile } from './demo'

test.use({ storageState: sessionFile('jugendwart') })

test('Folien für den Jahresbericht lassen sich herunterladen', async ({ page }) => {
  await page.route('**/api/v1/app/branding/', async (route) => {
    const response = await route.fetch()
    await route.fulfill({ response, json: { ...(await response.json()), logo_url: '/icons/icon-512.png' } })
  })
  await page.goto('/mitglieder/jahresmeldung')
  await expect(page.getByText('Die Jahresmeldung ist plausibel.')).toBeVisible()
  const year = await page.getByLabel('Berichtsjahr', { exact: true }).inputValue()
  const download = page.waitForEvent('download')
  const request = page.waitForRequest('**/annual-reports/slides/')
  await page.getByRole('button', { name: 'Folien (PowerPoint)' }).click()
  // The logo travels with the request; the server does not fetch it.
  expect((await request).headers()['content-type']).toContain('multipart/form-data')
  expect((await request).postDataBuffer()?.toString('latin1')).toContain('filename="logo.png"')
  const file = await download
  expect(file.suggestedFilename()).toBe(`Jahresbericht ${year}.pptx`)
  expect(readFileSync(await file.path()).subarray(0, 2).toString()).toBe('PK')
})

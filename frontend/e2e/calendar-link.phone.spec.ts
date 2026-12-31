import { expect, test } from '@playwright/test'
import { sessionFile } from './demo'
import { expectAboveKeyboard, installKeyboard, openKeyboard } from './keyboard'
import { overflow } from './settings'

test.describe('Kalender-Link am Handy', () => {
  test.use({ storageState: async ({}, use) => { await use(sessionFile('leitung.nord')) } })

  test('the lead of a department opens it with its own department', async ({ page }) => {
    await installKeyboard(page)
    await page.goto('/training')
    await page.getByRole('button', { name: 'Kalender-Link' }).tap()
    const dialog = page.getByRole('dialog', { name: 'Kalender-Link der Abteilung' })
    await expect(dialog.getByText(/^Abteilung: .*Nord/)).toBeVisible()
    expect(await overflow(page)).toBeLessThanOrEqual(0)
    const name = dialog.getByLabel(/^Name, z\. B\./)
    // Switched on by the desktop tests; alone, the notice about the switch is shown instead.
    const switchedOff = dialog.getByText(/sind ausgeschaltet/)
    await expect(name.or(switchedOff)).toBeVisible()
    if (await switchedOff.isVisible()) return
    await name.tap()
    await expectAboveKeyboard(name, await openKeyboard(page))
  })
})

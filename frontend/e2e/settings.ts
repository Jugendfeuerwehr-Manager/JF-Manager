import { expect, type Locator, type Page } from '@playwright/test'
import { authenticatorCode, password, type Account } from './demo'

/** Open a settings page and wait until the form can be used. */
export async function openSettings(page: Page, path: string, heading: string) {
  await page.goto(`/settings${path}`)
  await expect(page.getByRole('heading', { name: heading, level: 1 })).toBeVisible()
}

/**
 * Press a button whose request changes rights. The server asks for a confirmation (step-up) when the
 * last one is too old; a code from the authenticator app counts only once, so wait for the next one.
 */
export async function confirmed(page: Page, account: Account, press: () => Promise<void>, done: Locator) {
  await press()
  const dialog = page.getByRole('dialog', { name: 'Aktion bestätigen' })
  await expect(async () => {
    if (await done.isVisible()) return
    if (await dialog.isVisible()) {
      await dialog.getByLabel('Passwort', { exact: true }).fill(password())
      const code = dialog.getByLabel(/^Code aus der Authenticator-App/)
      if (await code.isVisible()) await code.fill(authenticatorCode(account))
      await dialog.getByRole('button', { name: 'Bestätigen' }).click()
    }
    await expect(done).toBeVisible({ timeout: 3_000 })
  }).toPass({ timeout: 75_000, intervals: [500, 2_000, 5_000, 10_000] })
}

export async function overflow(page: Page) {
  return page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth)
}

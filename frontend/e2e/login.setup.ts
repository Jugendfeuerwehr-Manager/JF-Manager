import { expect, test as setup } from '@playwright/test'
import { ACCOUNTS, authenticatorCode, password, sessionFile } from './demo'

for (const account of ACCOUNTS) {
  setup(`sign in ${account}`, async ({ page }) => {
    await page.goto('/login')
    await page.getByLabel('Benutzername').fill(account)
    await page.getByLabel('Passwort', { exact: true }).fill(password())
    await page.getByRole('button', { name: 'Anmelden', exact: true }).click()
    const code = page.getByLabel('Bestätigungscode')
    await expect(code.or(page.getByRole('navigation').first())).toBeVisible()
    if (await code.isVisible()) {
      await code.fill(authenticatorCode(account))
      await page.getByRole('button', { name: 'Bestätigen' }).click()
    }
    await expect(page).not.toHaveURL(/login/)
    await page.goto('/members')
    await expect(page.getByRole('heading', { name: 'Mitglieder', level: 1 })).toBeVisible()
    await page.context().storageState({ path: sessionFile(account) })
  })
}

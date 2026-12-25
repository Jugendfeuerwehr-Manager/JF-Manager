import { expect, test as setup } from '@playwright/test'
import { authenticatorCode, password, sessionFile, type Account } from './demo'

for (const account of ['jugendwart', 'betreuer.mitte'] satisfies Account[]) {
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

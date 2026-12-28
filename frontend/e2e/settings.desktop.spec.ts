import { expect, test, type Page } from '@playwright/test'
import { sessionFile } from './demo'
import { confirmed, openSettings } from './settings'

const navigation = (page: Page) => page.getByRole('navigation', { name: 'Einstellungen' })
const people = (page: Page) => page.getByRole('region', { name: 'Personen' })
const saveBar = (page: Page) => page.locator('.save-bar')

test.describe('Einstellungen', () => {
  test.use({ storageState: async ({}, use) => { await use(sessionFile('admin')) } })

  test('leads through the topics and back to the modules', async ({ page }) => {
    await openSettings(page, '', 'Einstellungen')
    await navigation(page).getByRole('link', { name: 'Rollen' }).click()
    await expect(page.getByRole('heading', { name: 'Rollen', level: 1 })).toBeVisible()
    await expect(navigation(page).getByRole('link', { name: 'Rollen' })).toHaveAttribute('aria-current', 'page')
    await page.getByRole('button', { name: 'Alle Bereiche' }).click()
    await expect(navigation(page)).toBeHidden()
    await expect(page.getByRole('navigation', { name: 'Bereiche' }).getByRole('link', { name: 'Dienste', exact: true })).toBeVisible()
  })

  test('finds a single setting', async ({ page }) => {
    await openSettings(page, '', 'Einstellungen')
    await page.getByRole('searchbox', { name: /Einstellung/ }).fill('Logo')
    await page.getByRole('main').getByRole('link', { name: /Auftritt|Name & Farbe/ }).first().click()
    await expect(page.getByLabel('Logo URL')).toBeVisible()
  })

  test('keeps the reason of a rejected e-mail template readable and offers the footer', async ({ page }) => {
    await page.goto('/settings/email-templates/new')
    await page.locator('#template-type-step').click()
    await page.getByRole('option', { name: 'Erinnerung: Rückmeldung offen' }).click()
    const code = page.locator('.monaco-editor').first()
    await expect(code).toContainText('_footer.html')
    await code.click()
    await page.keyboard.press('ControlOrMeta+A')
    await page.keyboard.insertText('<p>Eigene Erinnerung</p>\n'.repeat(60))

    const reason = page.getByText('Pflichtlinks fehlen')
    await confirmed(page, 'admin', () => page.getByRole('button', { name: 'Speichern' }).click(), reason)
    // The live preview refreshes after a second and must not clear the message.
    await page.waitForTimeout(2_500)
    await expect(reason).toBeVisible()
    const [message, editor] = [await page.locator('.save-error').boundingBox(), await code.boundingBox()]
    expect(message!.y + message!.height).toBeLessThanOrEqual(editor!.y)

    await page.getByRole('button', { name: 'Fußzeile einfügen' }).click()
    await expect(reason).toBeHidden()
    await page.getByRole('button', { name: 'Speichern' }).click()
    await expect(page).toHaveURL(/email-templates\/\d+/)
    await expect(page.getByText('Alles gespeichert')).toBeVisible()

    await page.getByLabel('Betreff').fill('Bitte melde dich')
    await page.getByRole('button', { name: 'Speichern' }).click()
    await expect(page.getByText('Alles gespeichert')).toBeVisible()
    await expect(page.getByText(/Zuletzt geändert/)).toBeVisible()
  })

  test('keeps old addresses working', async ({ page }) => {
    for (const [before, after] of [['/users', '/settings/people'], ['/role-templates', '/settings/roles'], ['/departments', '/settings/departments'], ['/log', '/settings/log']] as const) {
      await page.goto(before)
      await expect(page).toHaveURL(new RegExp(`${after}$`))
    }
  })

  test('warns before changes are lost and saves them in one place', async ({ page }) => {
    await openSettings(page, '/general', 'Auftritt')
    const name = page.getByLabel('Organisations-Kürzel')
    await expect(name).toBeVisible()
    await expect(saveBar(page)).toBeHidden()
    await name.fill('JF Browsertest')
    await expect(saveBar(page)).toBeVisible()

    await navigation(page).getByRole('link', { name: 'Bestellungen' }).click()
    await page.getByRole('alertdialog').getByRole('button', { name: 'Weiter bearbeiten' }).click()
    await expect(name).toHaveValue('JF Browsertest')

    await saveBar(page).getByRole('button', { name: 'Speichern' }).click()
    await expect(saveBar(page)).toBeHidden()
    await page.reload()
    await expect(name).toHaveValue('JF Browsertest')
  })

  test('opens every page without changes waiting to be saved', async ({ page }) => {
    test.slow()
    for (const id of ['general', 'vocabulary', 'login', 'privacy', 'member', 'service', 'training', 'order', 'email', 'push', 'security', 'ldap', 'oidc']) {
      await page.goto(`/settings/${id}`)
      await expect(page.getByRole('main').locator('input:visible, select:visible, textarea:visible').first()).toBeVisible()
      await page.waitForLoadState('networkidle')
      await expect(saveBar(page), id).toBeHidden()
    }
  })
})

test.describe('Personen und Rollen', () => {
  test.use({ storageState: async ({}, use) => { await use(sessionFile('admin')) } })
  // A confirmation may have to wait for the next code of the authenticator app.
  test.setTimeout(120_000)

  test('gives a role after showing what it changes', async ({ page }) => {
    await openSettings(page, '/people', 'Personen')
    await page.getByRole('searchbox', { name: 'Person suchen' }).fill('Sam Winter')
    await people(page).getByRole('link', { name: /Sam Winter/ }).click()
    await expect(page.getByRole('heading', { name: 'Sam Winter' })).toBeVisible()

    await page.getByRole('button', { name: 'Rolle an anderem Ort' }).click()
    const dialog = page.getByRole('dialog').filter({ hasText: 'Sam' })
    await dialog.getByRole('button', { name: /Musterstadt-Mitte/ }).click()
    await dialog.getByText('Jugendleiter', { exact: true }).click()
    await expect(dialog.getByText('Das ändert sich für Sam')).toBeVisible()
    await expect(dialog.getByText(/^\d+ Rechte dazu/)).toBeVisible()

    const change = page.getByRole('button', { name: 'Rollen in Jugendfeuerwehr Musterstadt-Mitte ändern' })
    await confirmed(page, 'admin', () => dialog.getByRole('button', { name: 'Übernehmen' }).click(), change)
    await expect(people(page).getByRole('link', { name: /Sam Winter/ })).toContainText('Jugendleiter in Jugendfeuerwehr Musterstadt-Mitte')
  })

  test('tells portal accounts from people without a role', async ({ page }) => {
    await openSettings(page, '/people', 'Personen')
    const parent = people(page).getByRole('link', { name: /Kerstin Hartmann/ })
    await expect(parent).toContainText('Portal')
    await parent.click()
    await expect(page.getByText('Das ist ein Portalzugang.')).toBeVisible()
    await expect(page.getByRole('button', { name: 'Rolle geben' })).toHaveCount(0)
    await expect(people(page).getByText('AnonymousUser')).toHaveCount(0)
  })

  test('creates a role with levels and changes it', async ({ page }) => {
    await openSettings(page, '/roles', 'Rollen')
    await page.getByRole('button', { name: 'Neue Rolle' }).click()
    await page.getByRole('textbox', { name: 'Name' }).fill('Zeltlagerteam')
    await page.getByRole('button', { name: /^Mitglieder/ }).click()
    const level = page.getByRole('group', { name: 'Rechte für Mitglieder', exact: true })
    await level.getByRole('button', { name: 'Ansehen' }).click()
    await confirmed(page, 'admin', () => saveBar(page).getByRole('button', { name: 'Speichern' }).click(), page.getByRole('heading', { name: 'Zeltlagerteam' }))
    await expect(page).toHaveURL(/\/settings\/roles\/\d+$/)

    if (!(await level.isVisible())) await page.getByRole('button', { name: /^Mitglieder/ }).click()
    await expect(level.getByRole('button', { name: 'Ansehen' })).toHaveAttribute('aria-pressed', 'true')
    await level.getByRole('button', { name: 'Bearbeiten' }).click()
    await expect(saveBar(page)).toContainText('2 Änderungen')
    await saveBar(page).getByRole('button', { name: 'Verwerfen' }).click()
    await expect(level.getByRole('button', { name: 'Ansehen' })).toHaveAttribute('aria-pressed', 'true')
    await expect(saveBar(page)).toBeHidden()
  })
})

test.describe('Rechte anderer Konten', () => {
  test('a department lead sees only the own department', async ({ browser }) => {
    const context = await browser.newContext({ storageState: sessionFile('leitung.nord') })
    const page = await context.newPage()
    await openSettings(page, '/people', 'Personen')
    await expect(people(page).getByRole('link', { name: /Kerstin Hartmann/ })).toHaveCount(0)
    await people(page).getByRole('link', { name: /Mira Brandt/ }).click()
    const roles = page.getByRole('region', { name: 'Rollen', exact: true })
    await expect(roles.getByText('Jugendfeuerwehr Musterstadt-Nord')).toBeVisible()
    await expect(roles.getByText('Jugendfeuerwehr Musterstadt-Mitte')).toHaveCount(0)
    // No role has been released for department leads in the demo.
    await expect(roles.getByRole('button')).toHaveCount(0)
    await page.goto('/settings/general')
    await expect(page.getByText('Du hast keine Berechtigung für diese Einstellungen.')).toBeVisible()
    await context.close()
  })

  test('everybody sees the own rights and cannot change them', async ({ browser }) => {
    const context = await browser.newContext({ storageState: sessionFile('betreuer.mitte') })
    const page = await context.newPage()
    await openSettings(page, '/people', 'Meine Rechte')
    await expect(page.getByText('Jugendleiter', { exact: true })).toBeVisible()
    await expect(page.getByRole('button', { name: /^Rollen in|Rolle geben|Ausnahmen bearbeiten/ })).toHaveCount(0)
    await context.close()
  })
})

import { expect, test, type Page } from '@playwright/test'
import { password, sessionFile } from './demo'
import { closeKeyboard, expectAboveKeyboard, installKeyboard, openKeyboard } from './keyboard'
import { useDepartment } from './members'

const dialog = (page: Page) => page.getByRole('dialog')

test.describe('Fenster mit offener Tastatur', () => {
  test.use({ storageState: async ({}, use) => { await use(sessionFile('admin')) } })
  test.beforeEach(async ({ page }) => {
    await useDepartment(page, 'Mitte')
    await installKeyboard(page)
  })

  test('keeps a single field and its buttons above the keyboard', async ({ page }) => {
    await page.goto('/groups')
    await page.getByRole('button', { name: 'Gruppe anlegen' }).tap()
    const field = dialog(page).getByLabel('Name der Gruppe')
    const save = dialog(page).getByRole('button', { name: 'Gruppe anlegen' })
    await field.tap()
    for (const pannedBy of [0, 150]) {
      const visible = await openKeyboard(page, pannedBy)
      await expectAboveKeyboard(dialog(page), visible)
      await field.fill('Gruppe Tastatur')
      await expectAboveKeyboard(field, visible)
      await expectAboveKeyboard(save, visible)
    }

    await closeKeyboard(page)
    await expect.poll(async () => {
      const box = (await dialog(page).boundingBox())!
      return Math.round(box.y + box.height)
    }).toBe(page.viewportSize()!.height)
  })

  test('keeps the last field of a long form and its buttons above the keyboard', async ({ page }) => {
    await page.goto('/aufnahme/voucher')
    await page.getByRole('button', { name: 'Voucher erstellen' }).tap()
    const field = dialog(page).locator('input:not([type=checkbox]), textarea').last()
    await field.tap()
    const visible = await openKeyboard(page)
    await expectAboveKeyboard(field, visible)
    await expectAboveKeyboard(dialog(page).getByRole('button', { name: 'Erstellen', exact: true }), visible)
  })

  test('keeps the filter of the member list above the keyboard', async ({ page }) => {
    await page.goto('/members')
    await page.getByRole('group', { name: 'Filter', exact: true }).getByRole('button', { name: 'Filter', exact: true }).tap()
    await dialog(page).getByRole('button', { name: 'Alter' }).tap()
    const field = dialog(page).getByLabel('Ab', { exact: true })
    await field.tap()
    const visible = await openKeyboard(page)
    await expectAboveKeyboard(field, visible)
    await expectAboveKeyboard(dialog(page).getByRole('button', { name: /anzeigen$/ }), visible)
  })
})

test('keeps the message of a cancellation and its buttons above the keyboard in the portal', async ({ page }) => {
  await installKeyboard(page)
  await page.goto('/login')
  await page.getByLabel('Benutzername').fill('eltern@demo.example.invalid')
  await page.getByLabel('Passwort', { exact: true }).fill(password())
  await page.getByRole('button', { name: 'Anmelden', exact: true }).tap()
  await expect(page).toHaveURL(/portal/)
  await page.goto('/portal/termine')
  await page.getByRole('button', { name: /abmelden/i }).first().tap()
  const field = dialog(page).getByLabel(/Kurze Nachricht/)
  await field.tap()
  const visible = await openKeyboard(page)
  await expectAboveKeyboard(field, visible)
  await expectAboveKeyboard(dialog(page).getByRole('button', { name: 'Abmeldung senden' }), visible)
})

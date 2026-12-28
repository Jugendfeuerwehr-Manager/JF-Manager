import { afterEach, beforeEach, describe, expect, it } from 'vitest'
import { flushPromises, mount, type VueWrapper } from '@vue/test-utils'
import PrimeVue from 'primevue/config'
import { askConfirmation } from '@/utils/confirmation'
import AppConfirmDialog from '../AppConfirmDialog.vue'

const QUESTION = { header: 'Vorlage löschen?', message: 'Übungen bleiben unverändert.', acceptLabel: 'Löschen', danger: true }
const button = (text: string) => [...document.querySelectorAll('button')].find((b) => b.textContent?.trim() === text)!

describe('askConfirmation with AppConfirmDialog', () => {
  let wrapper: VueWrapper
  beforeEach(() => {
    wrapper = mount(AppConfirmDialog, { attachTo: document.body, global: { plugins: [PrimeVue], stubs: { transition: false } } })
  })
  afterEach(() => { wrapper.unmount(); document.body.innerHTML = '' })

  it('shows the question and resolves to the pressed button', async () => {
    const accepted = askConfirmation(QUESTION)
    await flushPromises()
    expect(document.querySelector('[role="alertdialog"]')?.textContent).toContain('Übungen bleiben unverändert.')
    expect(button('Löschen').className).toContain('p-button-danger')
    button('Löschen').click()
    expect(await accepted).toBe(true)

    const rejected = askConfirmation(QUESTION)
    await flushPromises()
    button('Abbrechen').click()
    expect(await rejected).toBe(false)
  })

  it('counts closing the question as no', async () => {
    const answer = askConfirmation(QUESTION)
    await flushPromises()
    document.querySelector<HTMLElement>('.p-dialog-close-button')!.click()
    expect(await answer).toBe(false)
  })

  it('declines the open question when another one replaces it', async () => {
    const first = askConfirmation(QUESTION)
    const second = askConfirmation({ ...QUESTION, acceptLabel: 'Verwerfen' })
    expect(await first).toBe(false)
    await flushPromises()
    button('Verwerfen').click()
    expect(await second).toBe(true)
  })
})

import { afterEach, describe, expect, it } from 'vitest'
import { flushPromises, mount, type VueWrapper } from '@vue/test-utils'
import PrimeVue from 'primevue/config'
import AppDialog from '../AppDialog.vue'

let wrapper: VueWrapper

async function open(width: number, props: Record<string, unknown> = {}) {
  Object.defineProperty(window, 'innerWidth', { configurable: true, value: width })
  wrapper = mount(AppDialog, {
    attachTo: document.body,
    props: { visible: true, header: 'Übung kopieren', ...props },
    slots: { default: '<p>Inhalt</p>', footer: '<button>Fertig</button>' },
    global: { plugins: [PrimeVue] },
  })
  await flushPromises()
  return document.querySelector<HTMLElement>('[role="dialog"]')!
}

describe('AppDialog', () => {
  afterEach(() => {
    wrapper.unmount()
    document.body.innerHTML = ''
    Object.defineProperty(window, 'innerWidth', { configurable: true, value: 1024 })
  })

  it('is a normal modal window with all slots on a computer', async () => {
    const dialog = await open(1280)
    expect(dialog.className).not.toMatch(/app-dialog--/)
    expect(dialog.getAttribute('aria-modal')).toBe('true')
    expect(dialog.textContent).toContain('Übung kopieren')
    expect(dialog.textContent).toContain('Inhalt')
    expect(dialog.textContent).toContain('Fertig')
  })

  it('shows forms as a page with a back arrow on a phone', async () => {
    const dialog = await open(390)
    expect(dialog.classList.contains('app-dialog--page')).toBe(true)
    dialog.querySelector<HTMLElement>('.pi-arrow-left')!.click()
    expect(wrapper.emitted('update:visible')).toEqual([[false]])
  })

  it('shows short inputs as a sheet at the bottom edge on a phone', async () => {
    const dialog = await open(390, { kind: 'short' })
    expect(dialog.classList.contains('app-dialog--sheet')).toBe(true)
    expect(dialog.querySelector('.pi-arrow-left')).toBeNull()
  })

  it('stays open on Escape while it must not be closed', async () => {
    await open(390, { closable: false })
    document.dispatchEvent(new KeyboardEvent('keydown', { code: 'Escape' }))
    expect(wrapper.emitted('update:visible')).toBeUndefined()
  })
})

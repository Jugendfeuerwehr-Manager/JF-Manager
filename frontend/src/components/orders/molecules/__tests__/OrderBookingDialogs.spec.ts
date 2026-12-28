import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount, type VueWrapper } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import Select from 'primevue/select'
import { useInventoryStore } from '@/stores/inventory'
import type { StorageLocation } from '@/types/inventory'
import OrderLoanDialog from '../OrderLoanDialog.vue'
import OrderReceiptDialog from '../OrderReceiptDialog.vue'

let wrapper: VueWrapper
const button = (label: string) => [...document.querySelectorAll<HTMLButtonElement>('[role="dialog"] button')]
  .find(element => element.textContent?.trim() === label)!

describe('booking windows of an order', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.stubGlobal('matchMedia', () => ({ matches: false, addEventListener: vi.fn(), removeEventListener: vi.fn() }))
  })
  afterEach(() => {
    wrapper.unmount()
    document.body.innerHTML = ''
    vi.unstubAllGlobals()
  })

  it('books a delivery only with a storage location, never one of a member', async () => {
    useInventoryStore().locations = [
      { id: 1, name: 'Lager', is_member: false },
      { id: 2, name: 'Mila Wolf', is_member: true },
    ] as StorageLocation[]
    wrapper = mount(OrderReceiptDialog, { props: { visible: true, legacyCount: 0 }, global: { plugins: [PrimeVue] } })
    await flushPromises()
    const select = wrapper.findComponent(Select)
    expect(select.props('options')).toHaveLength(1)
    expect(button('Eingang buchen').disabled).toBe(true)

    select.vm.$emit('update:modelValue', 1)
    await flushPromises()
    button('Eingang buchen').click()
    expect(wrapper.emitted('confirm')).toEqual([[1]])
    expect(wrapper.emitted('update:visible')).toEqual([[false]])
    expect(wrapper.emitted('cancel')).toBeUndefined()
  })

  it('offers no loan while a receipt is missing, but still the change of status', async () => {
    wrapper = mount(OrderLoanDialog, { props: { visible: true, legacyCount: 0, missingReceiptCount: 2 }, global: { plugins: [PrimeVue] } })
    await flushPromises()
    expect(button('Ausleihe anlegen').disabled).toBe(true)
    button('Nur Status ändern').click()
    expect(wrapper.emitted('confirm')).toEqual([[false]])
  })

  it('reports closing without an answer, so the caller can reset its choice', async () => {
    wrapper = mount(OrderLoanDialog, { props: { visible: true, legacyCount: 0, missingReceiptCount: 0 }, global: { plugins: [PrimeVue] } })
    await flushPromises()
    document.querySelector<HTMLElement>('.p-dialog-close-button')!.click()
    expect(wrapper.emitted('cancel')).toHaveLength(1)
    expect(wrapper.emitted('confirm')).toBeUndefined()
  })
})

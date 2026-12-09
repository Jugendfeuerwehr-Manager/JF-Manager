import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import PrimeVue from 'primevue/config'
import ToastService from 'primevue/toastservice'

const assets = vi.fn()
const facets = vi.fn()
vi.mock('@/api/equipment', () => ({
  equipmentApi: {
    assets: (...args: unknown[]) => assets(...args),
    facets: (...args: unknown[]) => facets(...args),
    vehicles: vi.fn().mockResolvedValue({ data: [] }),
    asset: vi.fn(),
  },
}))
vi.mock('@/stores/auth', () => ({ useAuthStore: () => ({ hasPerm: () => true }) }))
const replace = vi.fn()
const route = { query: {} as Record<string, string> }
vi.mock('vue-router', () => ({ useRoute: () => route, useRouter: () => ({ replace }), RouterLink: { template: '<a><slot /></a>' } }))

import EquipmentStockView from '../EquipmentStockView.vue'

const FACETS = {
  total: 3,
  group: [{ value: 'KLD', label: 'Kleidung', count: 2 }, { value: 'GAS', label: 'Atemschutz', count: 1 }],
  status: [{ value: 'ready', label: 'Einsatzbereit', count: 3 }],
  place: [{ value: 'vehicle', label: 'Auf Fahrzeug', count: 1 }],
}

describe('Bestand: Filter', () => {
  beforeEach(() => {
    window.matchMedia = vi.fn().mockReturnValue({ matches: true, addEventListener: vi.fn(), removeEventListener: vi.fn() })
    assets.mockReset().mockResolvedValue({ data: { results: [], count: 0 } })
    facets.mockReset().mockResolvedValue({ data: FACETS })
  })

  it('wendet einen angeklickten Filter an', async () => {
    const wrapper = mount(EquipmentStockView, { global: { plugins: [PrimeVue, ToastService], stubs: { AssetDetailPanel: true, AssetActions: true, BulkInspectDialog: true } } })
    await flushPromises()
    expect(assets).toHaveBeenCalledTimes(1)
    const box = wrapper.find('#f-group-KLD')
    expect(box.exists()).toBe(true)
    await box.trigger('change')
    await flushPromises()
    expect(assets).toHaveBeenLastCalledWith(expect.objectContaining({ group: 'KLD' }))
  })

  it('wendet den Filter auch beim Klick auf die Beschriftung an', async () => {
    const wrapper = mount(EquipmentStockView, { attachTo: document.body, global: { plugins: [PrimeVue, ToastService], stubs: { AssetDetailPanel: true, AssetActions: true, BulkInspectDialog: true } } })
    await flushPromises()
    await wrapper.findAll('.facet__label')[1]!.trigger('click')
    await flushPromises()
    expect(assets).toHaveBeenLastCalledWith(expect.objectContaining({ group: 'GAS' }))
    await wrapper.find('#f-group-KLD').trigger('click')
    await flushPromises()
    expect(assets).toHaveBeenLastCalledWith(expect.objectContaining({ group: 'GAS,KLD' }))
    wrapper.unmount()
  })
})

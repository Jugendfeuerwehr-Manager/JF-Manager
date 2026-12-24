import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia } from 'pinia'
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
    tree: vi.fn().mockResolvedValue({ data: [] }),
    article: vi.fn(),
    articleSuggestions: vi.fn().mockResolvedValue({ data: { items: [], may_manage: true } }),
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
    localStorage.setItem('equipment.browse', 'filter')
    assets.mockReset().mockResolvedValue({ data: { results: [], count: 0 } })
    facets.mockReset().mockResolvedValue({ data: FACETS })
  })

  it('wendet einen angeklickten Filter an', async () => {
    const wrapper = mount(EquipmentStockView, { global: { plugins: [createPinia(), PrimeVue, ToastService], stubs: { AssetDetailPanel: true, AssetActions: true, BulkInspectDialog: true } } })
    await flushPromises()
    expect(assets).toHaveBeenCalledTimes(1)
    const box = wrapper.find('#f-group-KLD')
    expect(box.exists()).toBe(true)
    await box.trigger('change')
    await flushPromises()
    expect(assets).toHaveBeenLastCalledWith(expect.objectContaining({ group: 'KLD' }))
  })

  it('filtert die Liste nach dem gewählten Knoten im Baum', async () => {
    localStorage.setItem('equipment.browse', 'tree')
    const { equipmentApi } = await import('@/api/equipment')
    const size = { key: 'a:7|s:M', label: 'M', kind: 'size', count: 2, due: 0, overdue: 0, filter: { article: '7', size: 'M' }, children: [] }
    vi.mocked(equipmentApi.tree).mockResolvedValue({
      data: [{ key: 'g:KLD', label: 'Kleidung', kind: 'group', count: 3, due: 1, overdue: 1, filter: { group: 'KLD' }, children: [
        { key: 'a:7', label: 'Einsatzjacke', kind: 'article', count: 3, due: 1, overdue: 0, filter: { article: '7' }, children: [size] },
      ] }],
    } as never)
    vi.mocked(equipmentApi.article).mockResolvedValue({ data: { id: 7, group: 'KLD', group_name: 'Kleidung', name: 'Einsatzjacke', model: '', manufacturer: '', category: '', description: '', max_washes: null, retire_after_years: null, count: 3 } } as never)
    const wrapper = mount(EquipmentStockView, { global: { plugins: [createPinia(), PrimeVue, ToastService], stubs: { AssetDetailPanel: true, AssetActions: true, BulkInspectDialog: true, AssetEditDialog: true } } })
    await flushPromises()
    await wrapper.get('button.tree__label').trigger('click') // Gruppe: aufklappen und filtern
    await flushPromises()
    expect(assets).toHaveBeenLastCalledWith(expect.objectContaining({ group: 'KLD' }))
    await wrapper.findAll('button.tree__label')[1]!.trigger('click') // Artikel
    await flushPromises()
    await wrapper.findAll('button.tree__label')[2]!.trigger('click') // Größe M
    await flushPromises()
    expect(assets).toHaveBeenLastCalledWith(expect.objectContaining({ article: '7', size: 'M', group: undefined }))
    expect(wrapper.text()).toContain('Artikel · Kleidung')
  })

  it('wendet den Filter auch beim Klick auf die Beschriftung an', async () => {
    const wrapper = mount(EquipmentStockView, { attachTo: document.body, global: { plugins: [createPinia(), PrimeVue, ToastService], stubs: { AssetDetailPanel: true, AssetActions: true, BulkInspectDialog: true } } })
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

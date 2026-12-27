import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { reactive } from 'vue'
import PrimeVue from 'primevue/config'
import { useSettingsForms } from '@/composables/useSettingsForms'
import GroupPolicyCard from '../molecules/GroupPolicyCard.vue'
import type { GroupPolicyOverview } from '@/types/groupPolicies'

function overview(): GroupPolicyOverview {
  return {
    organization: { value: false, effective: false, editable: true, version: 1, members_in_several_groups: 0 },
    departments: [
      { id: 1, name: 'Musterstadt-Nord', code: 'nord', color: '#2563eb', value: true, effective: true, editable: true, version: 3, members_in_several_groups: 0 },
      { id: 2, name: 'Musterstadt-Ost', code: 'ost', color: '#16a34a', value: null, effective: false, editable: false, version: 0, members_in_several_groups: 0 },
    ],
  }
}

const { store, push } = vi.hoisted(() => ({
  store: {} as Record<string, unknown>,
  push: vi.fn(),
}))
vi.mock('@/stores/groupPolicies', () => ({ useGroupPoliciesStore: () => store }))
vi.mock('vue-router', () => ({ useRouter: () => ({ push }) }))

window.matchMedia ??= ((query: string) => ({ matches: false, media: query, addEventListener() {}, removeEventListener() {} })) as unknown as typeof window.matchMedia

function render() {
  return mount(GroupPolicyCard, {
    attachTo: document.body,
    global: { plugins: [PrimeVue], stubs: { RouterLink: { props: ['to'], template: '<a :href="to"><slot /></a>' } } },
  })
}

describe('GroupPolicyCard', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    Object.assign(store, reactive({
      overview: overview(),
      loading: false,
      saving: false,
      error: null,
      conflict: null,
      fetchPolicies: vi.fn(),
      saveChanges: vi.fn(async () => true),
      clearConflict: vi.fn(),
    }))
  })

  it('shows every department with its effective setting and names read-only rows', async () => {
    const wrapper = render()
    await flushPromises()
    expect(wrapper.text()).toContain('Musterstadt-Nord')
    expect(wrapper.text()).toContain('Mehrere Gruppen')
    expect(wrapper.text()).toContain('Eine Gruppe')
    expect(wrapper.text()).toContain('Musterstadt-Ost ist nur lesbar')
    expect(useSettingsForms().dirty.value).toBe(false)
    wrapper.unmount()
  })

  it('saves only the changed organisation default', async () => {
    const wrapper = render()
    await flushPromises()
    await wrapper.get('#group-policy-org').trigger('click')
    expect(wrapper.text()).toContain('Wie Organisation (mehrere)')
    expect(useSettingsForms().items.value).toEqual(['Gruppen'])
    await useSettingsForms().saveAll()
    await flushPromises()
    expect(store.saveChanges).toHaveBeenCalledWith([{ target: 'org', value: true }])
    expect(wrapper.text()).toContain('Gespeichert')
    wrapper.unmount()
  })

  it('lists conflicting members with links and leads to the group board', async () => {
    store.conflict = {
      target: 1, label: 'Musterstadt-Nord', code: 'multiple_groups_in_use', detail: '', count: 2, hidden_count: 1,
      members: [{ id: 9, full_name: 'Mia Becker', groups: ['Dienstbetrieb', 'Leistungsspange'] }],
    }
    const wrapper = render()
    await flushPromises()
    const dialog = document.body.textContent ?? ''
    expect(dialog).toContain('Musterstadt-Nord kann nicht umgestellt werden')
    expect(dialog).toContain('2 Mitglieder sind noch in mehreren Gruppen.')
    expect(dialog).toContain('Dienstbetrieb, Leistungsspange')
    expect(dialog).toContain('1 weiteres Mitglied ist nicht aufgeführt.')
    expect(document.body.querySelector('a[href="/members/9"]')).not.toBeNull()
    const toGroups = [...document.body.querySelectorAll('button')].find((b) => b.textContent?.includes('Zur Gruppenübersicht'))
    toGroups!.click()
    expect(store.clearConflict).toHaveBeenCalled()
    expect(push).toHaveBeenCalledWith('/groups')
    wrapper.unmount()
  })
})

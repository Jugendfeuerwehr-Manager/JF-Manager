import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import PrimeVue from 'primevue/config'
import GroupManagementView from '../GroupManagementView.vue'

type BoardGroup = { id: number; name: string; department?: number | null; allows_multiple?: boolean }

const { store, route, replace, auth, toast } = vi.hoisted(() => ({
  store: {
    groups: [] as BoardGroup[],
    members: [] as unknown[],
    loading: false,
    saving: false,
    fetchGroups: vi.fn(),
    fetchAllMembers: vi.fn(),
    createGroup: vi.fn(),
    updateGroup: vi.fn(),
    deleteGroup: vi.fn(),
    changeMemberGroups: vi.fn(),
  },
  route: { query: {} as Record<string, string> },
  replace: vi.fn(),
  auth: { perms: new Set<string>(), hasPerm(name: string) { return this.perms.has(name) } },
  toast: { add: vi.fn() },
}))
vi.mock('@/stores/groups', () => ({ useGroupsStore: () => store }))
vi.mock('@/stores/auth', () => ({ useAuthStore: () => auth }))
vi.mock('@/stores/departments', () => ({
  useDepartmentsStore: () => ({ departments: [{ id: 7, name: 'Musterstadt-Nord' }], fetchDepartments: vi.fn() }),
}))
vi.mock('vue-router', () => ({ useRoute: () => route, useRouter: () => ({ replace, push: vi.fn() }) }))
vi.mock('primevue/useconfirm', () => ({ useConfirm: () => ({ require: vi.fn() }) }))
vi.mock('primevue/usetoast', () => ({ useToast: () => toast }))
vi.mock('@/composables/usePrivateMedia', () => ({ usePrivateMedia: () => ({ value: undefined }) }))

const member = (id: number, name: string, groupIds: number | number[] | null) => ({
  id, name, lastname: 'Muster', full_name: `${name} Muster`, avatar_url: null,
  status: { id: 1, name: 'Aktiv', color: '#2e7d32' },
  department_ids: [7],
  groups: [groupIds ?? []].flat().map((groupId) => store.groups.find((g) => g.id === groupId) ?? { id: groupId, name: `Gruppe ${groupId}` }),
})

function dataTransfer() {
  return { setData: vi.fn(), effectAllowed: '' }
}

function render() {
  return mount(GroupManagementView, {
    attachTo: document.body,
    global: {
      plugins: [PrimeVue],
      directives: { tooltip: () => {} },
      stubs: {
        Dialog: { template: '<div class="dialog-stub"><slot /><slot name="footer" /></div>' },
        RouterLink: { props: ['to'], template: '<a :href="to"><slot /></a>' },
      },
    },
  })
}

describe('GroupManagementView', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    route.query = {}
    auth.perms = new Set(['members.change_member', 'members.change_group'])
    store.groups = [{ id: 1, name: 'Gruppe 1', department: 7, allows_multiple: false }]
    store.members = [member(10, 'Mila', 1), member(11, 'Jonas', null)]
    store.fetchGroups.mockResolvedValue(store.groups)
    store.fetchAllMembers.mockResolvedValue(store.members)
    store.changeMemberGroups.mockResolvedValue(undefined)
  })

  it('shows missing rights instead of an empty board', async () => {
    store.fetchAllMembers.mockRejectedValueOnce({ response: { status: 403 } })
    const wrapper = render()
    await flushPromises()
    expect(wrapper.text()).toContain('Keine Berechtigung für Gruppen')
    expect(wrapper.find('.group-board').exists()).toBe(false)
    wrapper.unmount()
  })

  it('has one main action, named group actions and text counts', async () => {
    const wrapper = render()
    await flushPromises()
    expect(wrapper.get('.overview-header__actions').findAll('button').map((b) => b.text())).toEqual(['Gruppe anlegen'])
    expect(wrapper.get('.overview-header__subtitle').text()).toBe('2 Mitglieder · 1 Gruppe')
    expect(wrapper.find('[aria-label="Gruppe Gruppe 1 umbenennen"]').exists()).toBe(true)
    expect(wrapper.find('[aria-label="Gruppe Gruppe 1 löschen"]').exists()).toBe(true)
    expect(wrapper.find('[aria-label="Gruppe von Mila Muster wählen"]').exists()).toBe(true)
    expect(wrapper.find('[aria-label="Mila Muster aus Gruppe 1 entfernen"]').exists()).toBe(true)
    expect(wrapper.text()).toContain('Eine Gruppe pro Mitglied')
    expect(wrapper.findAll('.column-count').map((c) => c.attributes('aria-label'))).toEqual(['1 Mitglied', '1 Mitglied'])
    wrapper.unmount()
  })

  it('filters from the URL search', async () => {
    route.query = { search: 'jon' }
    const wrapper = render()
    await flushPromises()
    expect(wrapper.text()).toContain('Jonas Muster')
    expect(wrapper.text()).not.toContain('Mila Muster')
    wrapper.unmount()
  })

  it('keeps rename and create errors at the field', async () => {
    store.createGroup.mockRejectedValue({ response: { status: 400, data: { name: ['Name bereits vergeben.'] } } })
    const wrapper = render()
    await flushPromises()

    await wrapper.get('[aria-label="Gruppe Gruppe 1 umbenennen"]').trigger('click')
    const rename = wrapper.get('[aria-label="Neuer Name für Gruppe 1"]')
    await rename.setValue('   ')
    await rename.trigger('keyup', { key: 'Enter' })
    expect(store.updateGroup).not.toHaveBeenCalled()
    expect(rename.attributes('aria-invalid')).toBe('true')
    expect(wrapper.get('#rename-error-1').text()).toBe('Bitte einen Namen eingeben.')

    await wrapper.get('#new-group-name').setValue('Gruppe 1')
    await wrapper.findAll('.dialog-stub button').find((b) => b.text() === 'Gruppe anlegen')!.trigger('click')
    await flushPromises()
    expect(wrapper.get('#new-group-error').text()).toBe('Name bereits vergeben.')
    expect(wrapper.get('#new-group-name').attributes('aria-describedby')).toBe('new-group-error')
    wrapper.unmount()
  })

  describe('several groups per member (#76)', () => {
    beforeEach(() => {
      store.groups = [
        { id: 1, name: 'Dienstbetrieb', department: 7, allows_multiple: true },
        { id: 2, name: 'Leistungsspange Vorbereitung 2027', department: 7, allows_multiple: true },
      ]
      store.members = [member(10, 'Mila', [1, 2]), member(11, 'Jonas', 1)]
    })

    async function drag(wrapper: ReturnType<typeof render>, name: string, fromColumn: number, toColumn: number, shiftKey = false) {
      const columns = wrapper.findAll('.group-column')
      const card = columns[fromColumn]!.findAll('.member-group-card').find((c) => c.text().includes(name))!
      await card.trigger('dragstart', { dataTransfer: dataTransfer() })
      await columns[toColumn]!.trigger('drop', { shiftKey })
      await flushPromises()
    }

    it('shows the rule, the hint and further groups on the card', async () => {
      const wrapper = render()
      await flushPromises()
      expect(wrapper.text()).toContain('Mehrere Gruppen pro Mitglied erlaubt')
      expect(wrapper.text()).toContain('Ziehen fügt hinzu, Shift + Ziehen verschiebt')
      expect(wrapper.get('.overview-header__subtitle').text()).toContain('1 in mehreren Gruppen')
      const chip = wrapper.findAll('.group-column')[1]!.get('.other-groups')
      expect(chip.text()).toBe('auch Leistungsspange Vorbereitung 2027')
      expect(chip.attributes('title')).toBe('Auch in: Leistungsspange Vorbereitung 2027')
      wrapper.unmount()
    })

    it('adds by dragging and moves with Shift', async () => {
      const wrapper = render()
      await flushPromises()
      await drag(wrapper, 'Jonas', 1, 2)
      expect(store.changeMemberGroups).toHaveBeenLastCalledWith(11, { add: [2], remove: [] })
      await drag(wrapper, 'Jonas', 1, 2, true)
      expect(store.changeMemberGroups).toHaveBeenLastCalledWith(11, { add: [2], remove: [1] })
      wrapper.unmount()
    })

    it('previews the drop while dragging and follows the Shift key', async () => {
      const wrapper = render()
      await flushPromises()
      const columns = wrapper.findAll('.group-column')
      const card = columns[1]!.findAll('.member-group-card').find((c) => c.text().includes('Jonas'))!
      await card.trigger('dragstart', { dataTransfer: dataTransfer() })
      await columns[2]!.trigger('dragover')
      const preview = wrapper.get('.drag-preview')
      expect(preview.attributes('role')).toBe('status')
      expect(preview.text()).toContain('Loslassen fügt hinzu zu „Leistungsspange Vorbereitung 2027“.')
      expect(preview.text()).toContain('Shift halten zum Verschieben')
      await columns[2]!.trigger('dragover', { shiftKey: true })
      expect(wrapper.get('.drag-preview').text()).toContain('Loslassen verschiebt nach „Leistungsspange Vorbereitung 2027“.')
      expect(wrapper.get('.drag-preview').text()).not.toContain('Shift halten')
      await card.trigger('dragend')
      expect(wrapper.find('.drag-preview').exists()).toBe(false)
      wrapper.unmount()
    })

    it('✕ removes from that group only', async () => {
      const wrapper = render()
      await flushPromises()
      await wrapper.get('[aria-label="Mila Muster aus Dienstbetrieb entfernen"]').trigger('click')
      await flushPromises()
      expect(store.changeMemberGroups).toHaveBeenCalledWith(10, { add: [], remove: [1] })
      expect(toast.add).toHaveBeenCalledWith(expect.objectContaining({ summary: 'Gespeichert' }))
      wrapper.unmount()
    })

    it('reports a refused change and keeps the board', async () => {
      store.changeMemberGroups.mockRejectedValue({ response: { status: 400, data: { groups: ['In dieser Abteilung ist nur eine Gruppe pro Mitglied erlaubt.'] } } })
      const wrapper = render()
      await flushPromises()
      await drag(wrapper, 'Jonas', 1, 2)
      expect(toast.add).toHaveBeenCalledWith(expect.objectContaining({
        summary: 'Nicht gespeichert', detail: 'In dieser Abteilung ist nur eine Gruppe pro Mitglied erlaubt.',
      }))
      wrapper.unmount()
    })

    it('offers no gestures without the right to change members', async () => {
      auth.perms = new Set()
      const wrapper = render()
      await flushPromises()
      expect(wrapper.find('[aria-label="Mila Muster aus Dienstbetrieb entfernen"]').exists()).toBe(false)
      expect(wrapper.find('[aria-label="Gruppen von Mila Muster wählen"]').exists()).toBe(false)
      expect(wrapper.get('.member-group-card').attributes('draggable')).toBe('false')
      expect(wrapper.text()).not.toContain('Einstellung ändern')
      wrapper.unmount()
    })
  })
})

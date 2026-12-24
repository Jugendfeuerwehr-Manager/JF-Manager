import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import PrimeVue from 'primevue/config'
import MemberEditView from '../MemberEditView.vue'

const { auth, members, departments, memberFields, push } = vi.hoisted(() => ({
  auth: { isOrgWide: false },
  members: {
    loading: false, statuses: [{ id: 1, name: 'Aktiv', color: '#16a34a' }, { id: 2, name: 'Probezeit', color: '#0284c7' }],
    groups: [] as { id: number, name: string, department: number | null, allows_multiple: boolean }[],
    statusOptions: [{ label: 'Aktiv', value: 1 }, { label: 'Probezeit', value: 2 }],
    fetchStatuses: vi.fn(), fetchGroups: vi.fn(), fetchMemberById: vi.fn(), updateMember: vi.fn(), createMember: vi.fn(),
  },
  departments: { loading: false, departments: [{ id: 1, name: 'Musterstadt-Nord', code: 'NORD' }], fetchDepartments: vi.fn() },
  memberFields: { ensureLoaded: vi.fn(), applicableTo: vi.fn((_ids: number[]): unknown[] => []) },
  push: vi.fn(),
}))
vi.mock('@/stores/auth', () => ({ useAuthStore: () => auth }))
vi.mock('@/stores/members', () => ({ useMembersStore: () => members }))
vi.mock('@/stores/departments', () => ({ useDepartmentsStore: () => departments }))
vi.mock('@/stores/memberFields', () => ({ useMemberFieldsStore: () => memberFields }))
vi.mock('@/composables/usePrivateMedia', () => ({ usePrivateMedia: () => ({ value: undefined }) }))
vi.mock('vue-router', () => ({ useRoute: () => ({ params: { id: '5' } }), useRouter: () => ({ push }) }))
vi.mock('primevue/usetoast', () => ({ useToast: () => ({ add: vi.fn() }) }))

window.matchMedia ??= ((query: string) => ({ matches: false, media: query, addEventListener() {}, removeEventListener() {} })) as unknown as typeof window.matchMedia
globalThis.ResizeObserver ??= class { observe() {} unobserve() {} disconnect() {} } as unknown as typeof ResizeObserver
window.HTMLElement.prototype.scrollIntoView ??= function () {}

const member = {
  id: 5, name: 'Lena', lastname: 'Weber', full_name: 'Lena Weber', birthday: '2014-03-14', age: 12, email: '', street: '',
  zip_code: '', city: '', phone: '', mobile: '', notes: '', joined: null, identityCardNumber: '', canSwimm: true, gender: '',
  status: { id: 1, name: 'Aktiv', color: '#16a34a' }, groups: [], storage_location: null, avatar: null, avatar_url: null,
  has_alert: false, department_ids: [1],
  parents: [{ id: 8, name: 'Daniel', lastname: 'Weber', full_name: 'Daniel Weber', phone: '', mobile: '', email: '', children: [5] }],
}

function render() {
  return mount(MemberEditView, {
    attachTo: document.body,
    global: { plugins: [PrimeVue], stubs: { RouterLink: { props: ['to'], template: '<a :href="to"><slot /></a>' } } },
  })
}

describe('MemberEditView', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    auth.isOrgWide = false
    members.fetchMemberById.mockResolvedValue(member)
    members.updateMember.mockResolvedValue(member)
    members.groups = []
    memberFields.applicableTo.mockReturnValue([])
  })

  it('shows only the age and never sends a birthday the user may not see', async () => {
    const { birthday: _hidden, ...withoutBirthday } = member
    members.fetchMemberById.mockResolvedValue(withoutBirthday)
    const wrapper = render()
    await flushPromises()
    expect(wrapper.find('#birthday').exists()).toBe(false)
    expect(wrapper.text()).toContain('12 Jahre')
    await wrapper.get('form').trigger('submit')
    await flushPromises()
    expect((members.updateMember.mock.calls[0]![1] as FormData).has('birthday')).toBe(false)
  })

  it('sends an empty group list so a member without groups stays without groups', async () => {
    const wrapper = render()
    await flushPromises()
    await wrapper.get('form').trigger('submit')
    await flushPromises()
    const body = members.updateMember.mock.calls[0]![1] as FormData
    expect(body.get('groups')).toBe('[]')
    wrapper.unmount()
  })

  it('keeps groups the field does not offer when saving', async () => {
    members.groups = [{ id: 3, name: 'Gruppe 1', department: 1, allows_multiple: false }]
    members.fetchMemberById.mockResolvedValue({
      ...member,
      groups: [{ id: 3, name: 'Gruppe 1', department: 1 }, { id: 9, name: 'Leistungsspange', department: 1 }],
    })
    const wrapper = render()
    await flushPromises()
    await wrapper.get('form').trigger('submit')
    await flushPromises()
    const body = members.updateMember.mock.calls[0]![1] as FormData
    expect(JSON.parse(body.get('groups') as string).sort()).toEqual([3, 9])
    expect(wrapper.get('label[for="group"]').text()).toBe('Gruppe')
    wrapper.unmount()
  })

  it('offers several groups where the department allows it and only groups of its departments', async () => {
    members.groups = [
      { id: 3, name: 'Dienstbetrieb', department: 1, allows_multiple: true },
      { id: 4, name: 'Leistungsspange', department: 1, allows_multiple: true },
      { id: 8, name: 'Gruppe Süd', department: 2, allows_multiple: false },
    ]
    members.fetchMemberById.mockResolvedValue({
      ...member,
      groups: [{ id: 3, name: 'Dienstbetrieb', department: 1 }, { id: 4, name: 'Leistungsspange', department: 1 }],
    })
    const wrapper = render()
    await flushPromises()
    expect(wrapper.get('label[for="group"]').text()).toBe('Gruppen')
    expect(wrapper.text()).toContain('Mehrere Gruppen möglich')
    expect(wrapper.text()).not.toContain('Gruppe Süd')
    await wrapper.get('form').trigger('submit')
    await flushPromises()
    const body = members.updateMember.mock.calls[0]![1] as FormData
    expect(JSON.parse(body.get('groups') as string).sort()).toEqual([3, 4])
    wrapper.unmount()
  })

  it('shows additional fields of the member and sends all of them, cleared ones too', async () => {
    memberFields.applicableTo.mockReturnValue([
      { id: 1, key: 'schule', label: 'Schule', field_type: 'text', options: [], help_text: '', department: null, active: true },
      { id: 2, key: 'rad', label: 'Fahrrad', field_type: 'checkbox', options: [], help_text: '', department: 1, active: true },
    ])
    members.fetchMemberById.mockResolvedValue({ ...member, extra_fields: { schule: 'Realschule' } })
    const wrapper = render()
    await flushPromises()
    expect(wrapper.text()).toContain('Zusatzangaben')
    expect((wrapper.get('#extra-schule').element as HTMLInputElement).value).toBe('Realschule')
    await wrapper.get('#extra-schule').setValue('')
    await wrapper.get('form').trigger('submit')
    await flushPromises()
    const body = members.updateMember.mock.calls[0]![1] as FormData
    expect(JSON.parse(body.get('extra_fields') as string)).toEqual({ schule: '', rad: false })
    wrapper.unmount()
  })

  it('locks departments for department-scoped editors and leaves them out of the request', async () => {
    const wrapper = render()
    await flushPromises()
    expect(wrapper.text()).toContain('Abteilungen ändert die Organisationsverwaltung.')
    expect(wrapper.text()).toContain('NORD · Musterstadt-Nord')
    await wrapper.get('form').trigger('submit')
    await flushPromises()
    const body = members.updateMember.mock.calls[0]![1] as FormData
    expect(body.has('departments')).toBe(false)
    expect(push).toHaveBeenCalledWith('/members/5')
    wrapper.unmount()
  })

  it('flags unsaved changes and selects the status as a choice', async () => {
    const wrapper = render()
    await flushPromises()
    expect(wrapper.text()).not.toContain('Ungespeicherte Änderungen')
    await wrapper.get('input[type="radio"][value="2"]').setValue(true)
    expect(wrapper.text()).toContain('Ungespeicherte Änderungen')
    expect(wrapper.get('.choice--selected').text()).toBe('Probezeit')
    wrapper.unmount()
  })

  it('counts errors per section, focuses the first invalid field and does not save', async () => {
    const wrapper = render()
    await flushPromises()
    await wrapper.get('#name').setValue('')
    await wrapper.get('form').trigger('submit')
    await flushPromises()
    expect(members.updateMember).not.toHaveBeenCalled()
    expect(wrapper.get('#name').attributes('aria-invalid')).toBe('true')
    expect(wrapper.get('#name').attributes('aria-describedby')).toBe('name-error')
    expect(wrapper.get('.section-nav__errors').attributes('aria-label')).toBe('1 Fehler')
    expect(wrapper.get('.action-bar__status').text()).toContain('1 Feld braucht deine Aufmerksamkeit')
    expect(document.activeElement?.id).toBe('name')
    wrapper.unmount()
  })

  it('shows linked guardians with a missing emergency number', async () => {
    const wrapper = render()
    await flushPromises()
    expect(wrapper.get('.parent').text()).toContain('Notfallnummer fehlt')
    wrapper.unmount()
  })
})

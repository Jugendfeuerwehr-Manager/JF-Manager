import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { reactive } from 'vue'
import PrimeVue from 'primevue/config'
import PeopleSection from '../organisms/PeopleSection.vue'

const { admin, auth, rights, route } = vi.hoisted(() => ({
  admin: { users: [] as unknown[], fetchAllUsers: vi.fn() },
  auth: { user: { id: 1, first_name: 'Lea', last_name: 'Winter', username: 'lea' }, hasPerm: vi.fn() },
  rights: { options: null as unknown, loadOptions: vi.fn() },
  route: { params: {} as Record<string, string> },
}))
vi.mock('@/stores/admin', () => ({ useAdminStore: () => admin }))
vi.mock('@/stores/auth', () => ({ useAuthStore: () => auth }))
vi.mock('@/stores/userRights', () => ({ useUserRightsStore: () => rights }))
vi.mock('vue-router', () => ({ useRoute: () => reactive(route), useRouter: () => ({ push: vi.fn(), replace: vi.fn() }) }))

const role = (name: string, department_id: number, department: string) => ({ template_id: 1, name, department_id, department })
const person = (id: number, full_name: string, patch: Record<string, unknown> = {}) => ({
  id, full_name, username: full_name.toLowerCase(), is_active: true, is_superuser: false, roles: [], mfa_enabled: true, ...patch,
})

async function render(width = 1280) {
  Object.defineProperty(window, 'innerWidth', { configurable: true, value: width })
  const wrapper = mount(PeopleSection, {
    global: {
      plugins: [PrimeVue],
      stubs: {
        RouterLink: { props: ['to'], template: '<a :href="to"><slot /></a>' },
        PersonDetail: { props: ['personId'], template: '<div class="detail">{{ personId }}</div>' },
        UserDetailForm: true,
      },
    },
  })
  await flushPromises()
  return wrapper
}
const names = (wrapper: Awaited<ReturnType<typeof render>>) => wrapper.findAll('.entry-list__item strong').map(entry => entry.text())

describe('PeopleSection', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    route.params = {}
    rights.options = null
    auth.hasPerm.mockReturnValue(true)
    admin.users = [
      person(2, 'Mia Hartmann', { roles: [role('Betreuer', 1, 'Nord'), role('Jugendleiter', 2, 'Süd')] }),
      person(3, 'Paul Brandt', { mfa_enabled: false }),
      person(4, 'Erik Nolte', { is_active: false, roles: [role('Betreuer', 1, 'Nord')] }),
      person(5, 'Notfall Konto', { is_superuser: true }),
    ]
  })

  it('shows everyone with the roles in words and marks who has none', async () => {
    const wrapper = await render()
    expect(names(wrapper)).toEqual(['Erik Nolte', 'Mia Hartmann', 'Notfall Konto', 'Paul Brandt'])
    expect(wrapper.text()).toContain('Betreuer in Nord · Jugendleiter in Süd')
    expect(wrapper.get('a[href="/settings/people/3"]').text()).toContain('Ohne Rolle')
    expect(wrapper.get('a[href="/settings/people/5"]').text()).toContain('Notfallkonto')
  })

  it('filters by department, missing role and search', async () => {
    const wrapper = await render()
    const chip = (label: string) => wrapper.findAll('.chip').find(entry => entry.text() === label)!
    await chip('Süd').trigger('click')
    expect(names(wrapper)).toEqual(['Mia Hartmann'])
    await chip('Ohne Rolle (1)').trigger('click')
    expect(names(wrapper)).toEqual(['Paul Brandt'])
    await chip('Alle').trigger('click')
    await wrapper.get('input[type="search"]').setValue('betreuer nord')
    expect(names(wrapper)).toEqual(['Erik Nolte', 'Mia Hartmann'])
  })

  it('shows either the list or the person on a phone', async () => {
    expect((await render(390)).find('.detail').exists()).toBe(false)
    route.params = { personId: '3' }
    const wrapper = await render(390)
    expect(wrapper.get('.detail').text()).toBe('3')
    expect(names(wrapper)).toEqual([])
    expect(wrapper.find('a[href="/settings/people"]').exists()).toBe(true)
  })

  it('offers delegates the people they may give roles, and themselves', async () => {
    auth.hasPerm.mockImplementation((permission: string) => permission === 'departments.can_delegate_roles')
    rights.options = { people: [{ id: 9, name: 'Tim Vogel' }] }
    const wrapper = await render()
    expect(admin.fetchAllUsers).not.toHaveBeenCalled()
    expect(names(wrapper)).toEqual(['Lea Winter (du)', 'Tim Vogel'])
    expect(wrapper.text()).not.toContain('Neues Konto')
  })

  it('shows only the own rights without any administration right', async () => {
    auth.hasPerm.mockReturnValue(false)
    const wrapper = await render()
    expect(wrapper.text()).toContain('Meine Rechte')
    expect(wrapper.get('.detail').text()).toBe('1')
    expect(names(wrapper)).toEqual([])
  })
})

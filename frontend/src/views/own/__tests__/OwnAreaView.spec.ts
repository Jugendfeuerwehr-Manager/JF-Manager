import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import OwnAreaView from '../OwnAreaView.vue'
import { portalApi } from '@/api/portal'
import { calendarApi, dutiesApi } from '@/api/duties'
import { accountLinksApi } from '@/api/accountLinks'
import { usePortalStore } from '@/stores/portal'

const { auth } = vi.hoisted(() => ({ auth: { linkedPerson: { member: true, children: true } } }))
vi.mock('@/stores/auth', () => ({ useAuthStore: () => auth }))
vi.mock('@/api/portal', () => ({
  portalApi: { useBase: vi.fn(), me: vi.fn(), person: vi.fn(), sessions: vi.fn() },
}))
vi.mock('@/api/accountLinks', () => ({ accountLinksApi: { requestRelease: vi.fn() } }))
vi.mock('@/api/duties', () => ({ dutiesApi: { list: vi.fn() }, calendarApi: { overview: vi.fn() } }))
const api = vi.mocked(portalApi)

const me = {
  account: { first_name: 'Tobias', last_name: 'Lehmann', email: '' },
  people: [
    { id: 1, relation: 'self', first_name: 'Tobias', last_name: 'Lehmann' },
    { id: 2, relation: 'child', first_name: 'Ella', last_name: 'Lehmann', age: 12 },
    { id: 3, relation: 'child', first_name: 'Ben', last_name: 'Lehmann', age: 9 },
  ],
  can_edit: { member: true, parent: true },
  evidence_notice: 'Nachweise pflegt eine andere Person.',
}

function render(section: 'dienste' | 'daten' | 'kinder') {
  return mount(OwnAreaView, {
    props: { section },
    global: {
      plugins: [PrimeVue],
      stubs: {
        RouterLink: { props: ['to'], template: '<a :href="to"><slot /></a>' },
        PortalSessionList: { template: '<div class="sessions-stub" />' },
        OwnDataPanel: { props: ['relation'], template: '<div class="data-stub">{{ relation }}</div>' },
      },
    },
  })
}

describe('OwnAreaView (PORTAL-04.3)', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.clearAllMocks()
    auth.linkedPerson = { member: true, children: true }
    vi.mocked(dutiesApi.list).mockResolvedValue({ data: { duties: [], member_open: [], open_count: 0 } } as never)
    vi.mocked(calendarApi.overview).mockResolvedValue({ data: { enabled: true, max: 10, unused_days: 180, subscriptions: [] } } as never)
    api.me.mockResolvedValue({ data: me } as never)
    api.person.mockResolvedValue({ data: { id: 1, relation: 'self', categories: [], contact: {} } } as never)
  })

  it('switches the person calls to /my/ and shows the own services', async () => {
    const wrapper = render('dienste')
    await flushPromises()
    expect(api.useBase).toHaveBeenCalledWith('/my')
    expect(usePortalStore().selectedPersonId).toBe(1)
    expect(wrapper.text()).toContain('Meine nächsten Dienste')
    expect(wrapper.text()).toContain('Kalender abonnieren')
    expect(wrapper.find('.sessions-stub').exists()).toBe(true)
    expect(wrapper.findAll('nav a').map(a => a.attributes('href'))).toEqual(['/ich/dienste', '/ich/daten', '/ich/kinder'])
  })

  it('shows the services an account is asked for as staff, without a member record (issue #57)', async () => {
    auth.linkedPerson = { member: false, children: false }
    const duty = { id: 7, title: 'Löschangriff', date: '2027-01-13', start_time: '19:00:00', end_time: '21:00:00', place: 'Gerätehaus', state: 'open', may_answer: true, restricted: true, session_status: 'published' }
    vi.mocked(dutiesApi.list).mockResolvedValue({ data: { duties: [duty], member_open: [], open_count: 1 } } as never)
    const wrapper = render('dienste')
    await flushPromises()
    expect(api.me).not.toHaveBeenCalled()
    expect(wrapper.get('.duty').attributes('href')).toBe('/ich/dienste/7')
    expect(wrapper.get('.duty').text()).toContain('Mi 13.01. · 19:00–21:00 Uhr')
    expect(wrapper.get('.duty').text()).toContain('Nur für Ausgewählte')
    expect(wrapper.text()).toContain('1 Rückmeldung offen')
    expect(wrapper.find('.sessions-stub').exists()).toBe(false)
  })

  it('offers only the children in the children section', async () => {
    const wrapper = render('kinder')
    await flushPromises()
    const chips = wrapper.findAll('[role="tab"]')
    expect(chips.map(c => c.text())).toEqual(['Ella · 12', 'Ben · 9'])
    expect(usePortalStore().selectedPersonId).toBe(2)
    await chips[1]!.trigger('click')
    expect(usePortalStore().selectedPersonId).toBe(3)
    expect(wrapper.text()).toContain('Dienste von Ben')
    expect(wrapper.text()).not.toContain('Kalender abonnieren')
    expect(api.person).toHaveBeenCalledWith(3)
  })

  it('asks account management to release the link from the data section', async () => {
    vi.mocked(accountLinksApi.requestRelease).mockResolvedValue({ data: { requested: true, new: true } } as never)
    const wrapper = render('daten')
    await flushPromises()
    expect(wrapper.find('.data-stub').text()).toBe('self')
    await wrapper.findAll('button').find(b => b.text().includes('Lösen beantragen'))!.trigger('click')
    await flushPromises()
    expect(wrapper.text()).toContain('Antrag gesendet')
  })

  it('explains an empty children section', async () => {
    api.me.mockResolvedValue({ data: { ...me, people: [me.people[0]] } } as never)
    const wrapper = render('kinder')
    await flushPromises()
    expect(wrapper.text()).toContain('Keine Kinder verknüpft')
  })
})

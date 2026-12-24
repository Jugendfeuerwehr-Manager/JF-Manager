import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import { dutiesApi } from '@/api/duties'
import DutyDetailView from '../DutyDetailView.vue'

vi.mock('@/api/duties', () => ({ dutiesApi: { list: vi.fn(), detail: vi.fn(), respond: vi.fn() } }))
vi.mock('@/stores/auth', () => ({ useAuthStore: () => ({ hasPerm: () => true }) }))
const api = vi.mocked(dutiesApi)

const duty = (over = {}) => ({
  id: 7, title: 'Löschangriff', date: '2027-01-13', start_time: '19:00:00', end_time: '21:00:00', place: 'Gerätehaus',
  department: { id: 1, name: 'Mitte' }, session_status: 'published', restricted: false, service_id: 3, state: 'open',
  reason_category: '', reason_note: '', late: false, version: 0, closes_at: '2027-01-11T19:00:00', overdue: false,
  may_answer: true, reason_required: true, public_note: 'Treffpunkt Halle', description: '',
  counts: { yes: 4, no: 1, open: 2, total: 7 }, people: null, may_open_plan: false, ...over,
})

async function render(over = {}) {
  api.detail.mockResolvedValue({ data: duty(over) } as never)
  const wrapper = mount(DutyDetailView, {
    props: { id: 7 },
    global: { plugins: [PrimeVue], stubs: { RouterLink: { props: ['to'], template: '<a :href="to"><slot /></a>' } } },
  })
  await flushPromises()
  return wrapper
}
type Wrapper = Awaited<ReturnType<typeof render>>
const button = (wrapper: Wrapper, text: string) => wrapper.findAll('button').filter(b => b.text() === text).at(-1)!

describe('DutyDetailView (issue #57)', () => {
  beforeEach(() => { setActivePinia(createPinia()); vi.resetAllMocks() })

  it('accepts with one tap and shows numbers without names', async () => {
    const wrapper = await render()
    expect(wrapper.text()).toContain('Deine Rückmeldung fehlt noch.')
    expect(wrapper.text()).toContain('4 zugesagt · 1 abgesagt · 2 offen')
    expect(wrapper.text()).toContain('Rückmeldung bis Mo 11.01., 19:00 Uhr. Ändern geht bis Dienstbeginn.')
    expect(wrapper.find('a[href="/training/sessions/7/plan"]').exists()).toBe(false)
    api.respond.mockResolvedValue({ data: duty({ state: 'yes', version: 1 }) } as never)
    await button(wrapper, 'Zusagen').trigger('click')
    await flushPromises()
    expect(api.respond).toHaveBeenCalledWith(7, { state: 'yes', reason_category: '', reason_note: '', version: 0 })
    expect(wrapper.text()).toContain('Du hast zugesagt.')
    expect(button(wrapper, 'Zugesagt').attributes('aria-pressed')).toBe('true')
  })

  it('demands the reason the department asks for before declining', async () => {
    const wrapper = await render()
    await button(wrapper, 'Absagen').trigger('click')
    await button(wrapper, 'Absagen').trigger('click')
    expect(api.respond).not.toHaveBeenCalled()
    expect(wrapper.get('[role="alert"]').text()).toContain('Bitte wähle einen Grund')
    await wrapper.get('input[value="urlaub"]').setValue()
    api.respond.mockResolvedValue({ data: duty({ state: 'no', reason_category: 'urlaub', version: 1 }) } as never)
    await button(wrapper, 'Absagen').trigger('click')
    await flushPromises()
    expect(api.respond.mock.calls[0]![1]).toMatchObject({ state: 'no', reason_category: 'urlaub' })
    expect(wrapper.text()).toContain('Du hast abgesagt (Urlaub).')
    expect(wrapper.find('[role="dialog"]').exists()).toBe(false)
  })

  it('reloads after an answer from another device and freezes started services', async () => {
    const wrapper = await render()
    api.respond.mockRejectedValue({ response: { status: 409, data: { code: 'stale', detail: 'Die Rückmeldung wurde inzwischen geändert.' } } })
    api.detail.mockResolvedValue({ data: duty({ state: 'no', version: 2, may_answer: false }) } as never)
    await button(wrapper, 'Zusagen').trigger('click')
    await flushPromises()
    expect(wrapper.text()).toContain('Du hast abgesagt.')
    expect(wrapper.text()).toContain('Rückmeldungen sind nicht mehr möglich.')
    expect(wrapper.findAll('.answer__buttons button')).toHaveLength(0)
  })

  it('explains a service that is not (any longer) visible', async () => {
    api.detail.mockRejectedValue({ response: { status: 404, data: {} } })
    const wrapper = mount(DutyDetailView, { props: { id: 7 }, global: { plugins: [PrimeVue], stubs: { RouterLink: true } } })
    await flushPromises()
    expect(wrapper.text()).toContain('Dienst nicht gefunden')
  })
})

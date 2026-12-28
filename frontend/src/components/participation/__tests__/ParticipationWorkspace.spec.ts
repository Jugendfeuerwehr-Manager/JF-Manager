import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount, RouterLinkStub } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import { staffResponsesApi } from '@/api/duties'
import { participationApi } from '@/api/participation'
import { askConfirmation } from '@/utils/confirmation'
import ParticipationWorkspace from '../ParticipationWorkspace.vue'

vi.mock('@/utils/confirmation', () => ({ askConfirmation: vi.fn() }))
vi.mock('@/api/duties', () => ({ staffResponsesApi: { list: vi.fn(), record: vi.fn(), ask: vi.fn() } }))
vi.mock('@/api/participation', () => ({
  participationApi: { config: vi.fn(), registrations: vi.fn(), setRegistration: vi.fn(), requestResponse: vi.fn(), markSeen: vi.fn(), assignment: vi.fn(), saveAssignment: vi.fn() },
  staffingTemplatesApi: {},
}))
const api = vi.mocked(participationApi)
const staffApi = vi.mocked(staffResponsesApi)

const registration = (over = {}) => ({ version: 1, reason_category: '', reason_note: null, source: 'portal_member', late: false, conflict: false, conflict_reasons: [], state_changed_at: '', slot: null, preferred_slot: null, ...over })
const row = (id: number, name: string, state: string, extra = {}) => ({
  member_id: id, name, lastname: 'Muster', group_ids: [1], in_target: true, state, waitlist_position: null,
  eligibility: { ok: true, reasons: [] }, registration: null, ...extra,
})
const members = () => [
  row(1, 'Anna', 'registered', { registration: registration({ version: 2, source: 'staff', late: true, conflict: true, conflict_reasons: ['Qualifikation abgelaufen'] }) }),
  row(2, 'Ben', 'waitlisted', { waitlist_position: 1, registration: registration() }),
  row(3, 'Cem', 'cancelled', { registration: registration({ reason_category: 'krankheit', reason_note: 'Fieber' }) }),
  row(4, 'Dora', 'no_response'),
  row(5, 'Emil', 'no_response', { eligibility: { ok: false, reasons: ['Alter fehlt'] } }),
  row(6, 'Finn', 'no_response', { asked_as_staff: true }),
]
const overview = (over: Record<string, unknown> = {}) => ({
  session: { id: 7, title: 'Übung', date: '2030-01-01', start_time: '18:00:00', status: 'published' }, mode: 'opt_in', revision: 1,
  deadlines: { registration_opens_at: null, registration_closes_at: '2029-12-30T18:00:00Z', cancellation_closes_at: '2030-01-01T16:00:00Z' },
  counts: { registered: 1, waitlisted: 1, cancelled: 1, expected: 0, no_response: 2, conflicts: 1, late: 1, seated: 1, max_participants: 4, min_participants: null, free: 3 },
  slots: [], extra_places: null, staffing: null, truncated: false, members: members(), ...over,
})
const config = {
  session: 7, revision: 1, mode: 'opt_in', portal_visible: true, public_note: '', eligibility: {}, eligibility_summary: null, slots: [], capacity: 4, waitlist_mode: 'auto',
  response_requested_at: null, defaults: { reminders_open: [], reminders_start: [] },
  effective: { registration_closes_at: '2029-12-30T18:00:00Z', cancellation_closes_at: '2030-01-01T16:00:00Z', staff_request: true, staff_response_closes_at: '2029-12-30T18:00:00Z' },
}
const person = (user_id: number, name: string, state: string, over = {}) => ({ user_id, name, state, late: false, source: null, responded_at: null, version: 0, reason_category: '', reason_note: null, ...over })
const staff = (over = {}) => ({
  request: true, closes_at: '2029-12-30T19:00:00', requested_at: null, restricted: false, can_manage: true,
  counts: { yes: 1, no: 1, open: 1, total: 3 },
  people: [person(11, 'Anna Auer', 'yes'), person(12, 'Bert Berg', 'no', { reason_category: 'urlaub', late: true }), person(13, 'Cem Can', 'open')], ...over,
})

async function render({ data = overview(), staffData = staff(), canManage = true }: { data?: unknown, staffData?: unknown, canManage?: boolean } = {}) {
  api.registrations.mockResolvedValue({ data } as never)
  staffApi.list.mockResolvedValue({ data: staffData } as never)
  const wrapper = mount(ParticipationWorkspace, { props: { sessionId: 7, canManage }, global: { plugins: [PrimeVue], stubs: { RouterLink: RouterLinkStub } } })
  await flushPromises()
  return wrapper
}
type Wrapper = Awaited<ReturnType<typeof render>>
const buttonNamed = (wrapper: Wrapper, text: string) => wrapper.findAll('button').find(button => button.text() === text)
const personRow = (wrapper: Wrapper, id: number) => wrapper.get(`[data-answer="${id}"]`)
/** The server's answer to the next recording and to the reload after it. */
function answersWith(id: number, state: string, extra = {}) {
  api.setRegistration.mockResolvedValue({ data: {} } as never)
  api.registrations.mockResolvedValue({ data: overview({ members: members().map(item => (item.member_id === id ? { ...item, state, registration: registration({ version: 9 }), ...extra } : item)) }) } as never)
}

describe('ParticipationWorkspace', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.resetAllMocks()
    api.config.mockResolvedValue({ data: config } as never)
    api.markSeen.mockResolvedValue({ data: {} } as never)
    Element.prototype.scrollIntoView = vi.fn()
  })
  afterEach(() => { Object.defineProperty(window, 'innerWidth', { configurable: true, value: 1024 }) })

  it('groups people by their answer with reasons and warnings, open ones first', async () => {
    const wrapper = await render()
    expect(wrapper.findAll('.answers__section h3').map(title => title.text())).toEqual(['Ohne Antwort 1', 'Warteliste 1', 'Angemeldet 1', 'Abgemeldet 1', 'Voraussetzungen nicht erfüllt 1', 'Als Betreuer/in gefragt 1'])
    const text = wrapper.text()
    for (const part of ['1 von 4 Plätzen angemeldet', '1 ohne Antwort', 'Warteliste, Platz 1', 'Krankheit · Fieber', 'nach Frist erfasst · durch Betreuende erfasst', 'Voraussetzung nicht mehr erfüllt: Qualifikation abgelaufen', 'Voraussetzungen nicht erfüllt: Alter fehlt']) expect(text).toContain(part)
    expect(api.markSeen).toHaveBeenCalledWith(7)
    // The server would refuse to register somebody who does not meet the requirements.
    expect(personRow(wrapper, 5).find('.answer__yes').exists()).toBe(false)
  })

  it('records a refusal with one tap, then takes a reason and offers only the opposite answer', async () => {
    const wrapper = await render()
    answersWith(4, 'cancelled')
    await personRow(wrapper, 4).get('button[aria-label="Dora Muster: Abmelden"]').trigger('click')
    await flushPromises()
    expect(api.setRegistration).toHaveBeenCalledWith(7, 4, expect.objectContaining({ target: 'cancelled', reason_category: '' }))
    expect(wrapper.get('.workspace__undo').text()).toContain('Dora Muster: Abgemeldet')
    // Nobody can be made "unanswered" again, so nothing promises that.
    expect(buttonNamed(wrapper, 'Rückgängig')).toBeUndefined()
    expect(buttonNamed(wrapper, 'Doch anmelden')).toBeDefined()
    await buttonNamed(wrapper, 'Grund angeben')!.trigger('click')
    await flushPromises()
    await personRow(wrapper, 4).findAll('.answer__reasons button').find(button => button.text() === 'Urlaub')!.trigger('click')
    await flushPromises()
    expect(api.setRegistration).toHaveBeenLastCalledWith(7, 4, expect.objectContaining({ target: 'cancelled', reason_category: 'urlaub', version: 9 }))
  })

  it('brings back an earlier refusal including its reason', async () => {
    const wrapper = await render()
    answersWith(3, 'registered')
    await personRow(wrapper, 3).get('.answer__person').trigger('click')
    await personRow(wrapper, 3).findAll('.answer__actions button').find(button => button.text() === 'Anmelden')!.trigger('click')
    await flushPromises()
    await buttonNamed(wrapper, 'Rückgängig')!.trigger('click')
    await flushPromises()
    expect(api.setRegistration).toHaveBeenLastCalledWith(7, 3, expect.objectContaining({ target: 'cancelled', reason_category: 'krankheit', reason_note: 'Fieber' }))
  })

  it('says what really happened when the place was gone', async () => {
    const wrapper = await render()
    answersWith(4, 'waitlisted', { waitlist_position: 2 })
    await personRow(wrapper, 4).get('.answer__yes').trigger('click')
    await flushPromises()
    expect(wrapper.get('.workspace__undo').text()).toContain('Dora Muster: Warteliste, Platz 2')
  })

  it('shows the refusal of the server', async () => {
    const wrapper = await render()
    api.setRegistration.mockRejectedValue(Object.assign(new Error('x'), { response: { status: 400, data: { detail: 'Frist abgelaufen.' } } }))
    await personRow(wrapper, 4).get('.answer__yes').trigger('click')
    await flushPromises()
    expect(wrapper.get('[role="alert"]').text()).toContain('Dora Muster')
    expect(wrapper.find('.workspace__undo').exists()).toBe(false)
  })

  it('counts expected people as coming where everybody is planned', async () => {
    const data = overview({ mode: 'opt_out', counts: { ...overview().counts, seated: 1, expected: 3, max_participants: null }, members: members().map(item => (item.state === 'no_response' ? { ...item, state: 'expected' } : item)) })
    const wrapper = await render({ data })
    expect(wrapper.get('[data-audience="members"]').text()).toContain('4 von 5 eingeplant')
    expect(wrapper.text()).toContain('Ohne Rückmeldung, eingeplant')
  })

  it('records paper applications for a wished position next to the assignment', async () => {
    api.assignment.mockRejectedValue(new Error('x'))
    const data = overview({ mode: 'assignment', slots: [{ id: 5, label: 'Wachführung', min: 1, max: 1, rule: {}, rule_summary: null, position: 0, seated: 0 }] })
    const wrapper = await render({ data })
    expect(api.assignment).toHaveBeenCalledWith(7)
    await buttonNamed(wrapper, 'Alle Personen')!.trigger('click')
    await wrapper.get('#answer-wish').setValue('5')
    answersWith(4, 'applied')
    await personRow(wrapper, 4).get('button[aria-label="Dora Muster: Bewerbung erfassen"]').trigger('click')
    await flushPromises()
    expect(api.setRegistration).toHaveBeenCalledWith(7, 4, expect.objectContaining({ target: 'applied', slot: 5 }))
  })

  it('asks only after the question and names people without a portal account', async () => {
    const wrapper = await render()
    vi.mocked(askConfirmation).mockResolvedValueOnce(false)
    await buttonNamed(wrapper, '1 Person um Rückmeldung bitten')!.trigger('click')
    await flushPromises()
    expect(api.requestResponse).not.toHaveBeenCalled()
    vi.mocked(askConfirmation).mockResolvedValueOnce(true)
    api.requestResponse.mockResolvedValue({ data: { asked: 3, without_account: 1, response_requested_at: '2029-12-20T10:00:00Z' } } as never)
    await buttonNamed(wrapper, '1 Person um Rückmeldung bitten')!.trigger('click')
    await flushPromises()
    expect(wrapper.text()).toContain('3 Personen wurden um Rückmeldung gebeten. Eine Person hat kein Portalkonto')
    expect(wrapper.text()).toContain('Zuletzt gebeten:')
  })

  it.each([
    ['readers', { canManage: false, staffData: staff({ can_manage: false }) }, null],
    ['drafts', { data: overview({ session: { ...overview().session, status: 'draft' } }) }, 'sobald die Übung veröffentlicht ist'],
    ['begun exercises', { data: overview({ session: { ...overview().session, date: '2020-01-01' } }) }, 'wird im Dienstbuch erfasst'],
  ])('offers no recording and no asking for %s', async (_name, options, hint) => {
    const wrapper = await render(options)
    expect(wrapper.find('.answer__yes, .answer__no, .answer__person[aria-expanded]').exists()).toBe(false)
    expect(wrapper.text()).not.toContain('um Rückmeldung bitten')
    if (hint) expect(wrapper.text()).toContain(hint)
  })

  it('keeps asking and the settings in reach on a phone', async () => {
    Object.defineProperty(window, 'innerWidth', { configurable: true, value: 390 })
    const wrapper = await render()
    expect(wrapper.find('.workspace__aside').exists()).toBe(false)
    expect(wrapper.get('.workspace__foot').text()).toContain('1 Person um Rückmeldung bitten')
    expect(wrapper.get('.workspace__settings').text()).toContain('Anmeldung bis')
  })
})

describe('ParticipationWorkspace, staff (issue #57)', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.resetAllMocks()
    api.config.mockResolvedValue({ data: config } as never)
    api.markSeen.mockResolvedValue({ data: {} } as never)
  })

  it('records an answer of the staff and asks the rest', async () => {
    const wrapper = await render()
    await wrapper.get('[data-audience="staff"]').trigger('click')
    expect(wrapper.text()).toContain('Urlaub · nach Frist')
    vi.mocked(askConfirmation).mockResolvedValue(true)
    staffApi.ask.mockResolvedValue({ data: { asked: 1, without_account: 0, response_requested_at: '2029-12-20T10:00:00' } } as never)
    await buttonNamed(wrapper, '1 Person um Rückmeldung bitten')!.trigger('click')
    await flushPromises()
    expect(api.requestResponse).not.toHaveBeenCalled()
    expect(wrapper.text()).toContain('Eine Person wurde um Rückmeldung gebeten.')
    staffApi.record.mockResolvedValue({ data: staff({ counts: { yes: 2, no: 1, open: 0, total: 3 }, people: [person(13, 'Cem Can', 'yes', { version: 1 })] }) } as never)
    await wrapper.get('button[aria-label="Cem Can: Zusagen"]').trigger('click')
    await flushPromises()
    expect(staffApi.record).toHaveBeenCalledWith(7, 13, { state: 'yes', reason_category: '', reason_note: '', version: 0 })
    expect(wrapper.get('.workspace__undo').text()).toContain('Cem Can: Zugesagt')
  })

  it('starts with the staff of a restricted service and leaves them out where they are not asked', async () => {
    const restricted = await render({ staffData: staff({ restricted: true }) })
    expect(restricted.get('[data-audience="staff"]').attributes('aria-pressed')).toBe('true')
    setActivePinia(createPinia())
    const without = await render({ staffData: staff({ request: false, counts: { yes: 0, no: 0, open: 1, total: 1 }, people: [person(13, 'Cem Can', 'open')] }) })
    expect(without.find('[data-audience="staff"]').exists()).toBe(false)
  })
})

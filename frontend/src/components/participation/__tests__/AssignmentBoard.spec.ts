import PrimeVue from 'primevue/config'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import AssignmentBoard from '../AssignmentBoard.vue'
import { participationApi, type AssignmentBoard as Board, type BoardApplicant } from '@/api/participation'
import { AUTOSAVE_DELAY_MS, useAssignmentStore } from '@/stores/assignment'

vi.mock('@/api/participation', () => ({
  participationApi: { assignment: vi.fn(), saveAssignment: vi.fn(), publishAssignment: vi.fn() },
}))
const api = vi.mocked(participationApi)
const apiError = (status: number, data: Record<string, unknown>) => Object.assign(new Error('x'), { response: { status, data } })

const person = (id: number, name: string, over: Partial<BoardApplicant> = {}): BoardApplicant => ({
  member_id: id, name, lastname: 'Test', state: 'applied', version: 1, applied_at: `2030-01-0${id}T10:00:00Z`,
  preferred_slot: null, general_ok: true, general_reasons: [], fits: [2], reasons: { 1: ['Qualifikation ‚Gruppenführer‘ fehlt'] },
  notes: [], qualifications: [], recent_assignments: 0, draft: null, published: null, conflict: false, ...over,
})
const board = (over: Partial<Board> = {}): Board => ({
  session: 7, mode: 'assignment', revision: 4, published_at: null, keep_open: false, dirty: false,
  slots: [{ id: 1, label: 'Wachführung', min: 1, max: 1, drafted: 0 }, { id: 2, label: 'Trupp', min: 1, max: 2, drafted: 0 }],
  extra_places: 0, extra_drafted: 0, staffing: { met: false, required: 2, fulfilled: 0, missing: [], text: '', slots: [] },
  applicants: [
    person(1, 'Lea', { fits: [1, 2], reasons: {}, qualifications: ['Gruppenführer'], preferred_slot: 1 }),
    person(2, 'Ole', { recent_assignments: 2 }),
    person(3, 'Ida'),
  ],
  draft: {}, ...over,
})

async function mountBoard(over: Partial<Board> = {}) {
  api.assignment.mockResolvedValue({ data: board(over) } as never)
  const wrapper = mount(AssignmentBoard, { props: { sessionId: 7, canManage: true }, global: { plugins: [PrimeVue] } })
  await flushPromises()
  return wrapper
}

const dataTransfer = () => ({ setData: vi.fn(), effectAllowed: '' })

describe('AssignmentBoard', () => {
  const width = (value: number) => Object.defineProperty(window, 'innerWidth', { configurable: true, value })
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.resetAllMocks()
    api.saveAssignment.mockImplementation(async (_id, body) => ({ data: board({ revision: body.revision + 1, draft: body.draft }) }) as never)
  })
  afterEach(() => { width(1024); vi.useRealTimers() })

  it('lists applications with fit, wish, chips and fairness hint and the positions with minimum', async () => {
    const wrapper = await mountBoard()
    expect(wrapper.text()).toContain('Bewerbungen (3)')
    expect(wrapper.text()).toContain('passt für: Wachführung, Trupp')
    expect(wrapper.text()).toContain('Wunsch: Wachführung')
    expect(wrapper.text()).toContain('Gruppenführer')
    expect(wrapper.text()).toContain('2× zugeteilt in 90 Tagen')
    expect(wrapper.text()).toContain('mind. 1')
    expect(wrapper.text()).toContain('Mindestbesetzung: 0 von 2 erfüllt')
  })

  it('assigns by choosing a person, with the reason where a position does not fit', async () => {
    const wrapper = await mountBoard()
    const card = wrapper.findAll('article.card').find(c => c.text().includes('Ole'))!
    await card.get('.card__main').trigger('click')
    expect(card.get('.card__targets').text()).toContain('Wachführung: Qualifikation ‚Gruppenführer‘ fehlt')
    await card.findAll('.card__targets button').find(b => b.text() === 'Trupp')!.trigger('click')
    const store = useAssignmentStore()
    expect(store.draft).toEqual({ 2: 2 })
    expect(wrapper.text()).toContain('Bewerbungen (2)')
    await wrapper.get('button[aria-label="Ole Test zurück zu den Bewerbungen"]').trigger('click')
    expect(store.draft).toEqual({})
  })

  it('fills a position on the phone from a list that puts wishes first', async () => {
    width(390)
    const wrapper = await mountBoard()
    expect(wrapper.find('article.card').exists()).toBe(false)
    await wrapper.findAll('.zone__fill')[0]!.trigger('click')
    const picker = wrapper.findComponent({ name: 'PositionPicker' })
    expect(picker.props('label')).toBe('Wachführung')
    const candidates = picker.props('candidates') as Array<{ person: BoardApplicant, blocked: string | null }>
    expect(candidates.filter(c => !c.blocked).map(c => c.person.name)).toEqual(['Lea'])
    picker.vm.$emit('assign', 1)
    await flushPromises()
    expect(useAssignmentStore().draft).toEqual({ 1: 1 })
    // The only place is taken, so the list closes.
    expect(picker.props('target')).toBeNull()
  })

  it('saves the draft by itself, one request after the other', async () => {
    const wrapper = await mountBoard()
    vi.useFakeTimers()
    const store = useAssignmentStore()
    let answer!: (value: unknown) => void
    api.saveAssignment.mockImplementationOnce(() => new Promise(resolve => { answer = resolve }) as never)
    store.assign(1, 1)
    store.assign(2, 2)
    await vi.advanceTimersByTimeAsync(AUTOSAVE_DELAY_MS)
    expect(api.saveAssignment).toHaveBeenCalledTimes(1)
    expect(api.saveAssignment).toHaveBeenLastCalledWith(7, { revision: 4, draft: { 1: 1, 2: 2 } })
    // Another change while the request is running must neither get lost nor use the old revision.
    store.assign(3, 2)
    await vi.advanceTimersByTimeAsync(AUTOSAVE_DELAY_MS)
    expect(api.saveAssignment).toHaveBeenCalledTimes(1)
    answer({ data: board({ revision: 5, draft: { 1: 1, 2: 2 } }) })
    await vi.advanceTimersByTimeAsync(AUTOSAVE_DELAY_MS)
    expect(store.draft).toEqual({ 1: 1, 2: 2, 3: 2 })
    expect(api.saveAssignment).toHaveBeenLastCalledWith(7, { revision: 5, draft: { 1: 1, 2: 2, 3: 2 } })
    expect(store.dirty).toBe(false)
    expect(wrapper.text()).toContain('Entwurf gespeichert, noch nicht veröffentlicht')
  })

  it('saves an open change when the page is left', async () => {
    const wrapper = await mountBoard()
    useAssignmentStore().assign(1, 1)
    wrapper.unmount()
    await flushPromises()
    expect(api.saveAssignment).toHaveBeenCalledWith(7, { revision: 4, draft: { 1: 1 } })
  })

  it('drags a card onto a position and greys out unsuitable positions while dragging', async () => {
    const wrapper = await mountBoard()
    const card = wrapper.findAll('article.card').find(c => c.text().includes('Ole'))!
    await card.trigger('dragstart', { dataTransfer: dataTransfer() })
    const zones = wrapper.findAll('.zone')
    expect(zones[0]!.classes()).toContain('zone--blocked')
    expect(zones[0]!.text()).toContain('Gruppenführer‘ fehlt')
    await zones[0]!.trigger('drop')
    expect(useAssignmentStore().draft).toEqual({})
    await card.trigger('dragstart', { dataTransfer: dataTransfer() })
    await zones[1]!.trigger('drop')
    expect(useAssignmentStore().draft).toEqual({ 2: 2 })
  })

  it('saves and publishes with the revision and shows a 409 conflict with both ways out', async () => {
    const wrapper = await mountBoard()
    api.saveAssignment.mockRejectedValueOnce(apiError(409, { code: 'stale', current: board({ revision: 9, draft: { 3: 2 } }) }))
    const store = useAssignmentStore()
    store.assign(1, 1)
    await store.flush()
    await flushPromises()
    expect(api.saveAssignment).toHaveBeenCalledWith(7, { revision: 4, draft: { 1: 1 } })
    expect(wrapper.text()).toContain('inzwischen von jemand anderem geändert')
    await wrapper.findAll('button').find(b => b.text().includes('Meinen Entwurf auf neuen Stand'))!.trigger('click')
    expect(store.draft).toEqual({ 1: 1 })
    expect(store.board!.revision).toBe(9)
    api.saveAssignment.mockResolvedValue({ data: board({ revision: 10, draft: { 1: 1 } }) } as never)
    api.publishAssignment.mockResolvedValue({ data: board({ revision: 11, draft: { 1: 1 }, published_at: '2030-01-05T10:00:00Z' }) } as never)
    expect(await store.publish(true)).toBe(true)
    expect(api.publishAssignment).toHaveBeenCalledWith(7, { revision: 10, keep_open: true })
  })

  it('is read-only without permission', async () => {
    api.assignment.mockResolvedValue({ data: board() } as never)
    const wrapper = mount(AssignmentBoard, { props: { sessionId: 7, canManage: false }, global: { plugins: [PrimeVue] } })
    await flushPromises()
    expect(wrapper.find('.card__main[aria-expanded]').exists()).toBe(false)
    expect(wrapper.text()).not.toContain('Zuteilung veröffentlichen')
  })
})

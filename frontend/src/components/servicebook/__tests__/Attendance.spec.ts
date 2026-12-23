import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import PrimeVue from 'primevue/config'
import Tooltip from 'primevue/tooltip'
import AttendanceManager from '../organisms/AttendanceManager.vue'

const { servicesApi, toastAdd } = vi.hoisted(() => ({
  servicesApi: { getAttendanceBoard: vi.fn(), updateAttendanceBoard: vi.fn() },
  toastAdd: vi.fn(),
}))
vi.mock('@/api/servicebook', () => ({ servicesApi }))
vi.mock('primevue/usetoast', () => ({ useToast: () => ({ add: toastAdd }) }))
const { confirmRequire } = vi.hoisted(() => ({ confirmRequire: vi.fn() }))
vi.mock('primevue/useconfirm', () => ({ useConfirm: () => ({ require: confirmRequire }) }))

const global = {
  plugins: [PrimeVue],
  directives: { tooltip: Tooltip },
  stubs: { RouterLink: { props: ['to'], template: '<a :data-to="JSON.stringify(to)"><slot /></a>' } },
}

function board() {
  return {
    members: [
      { id: 1, full_name: 'Lena Weber', state: null },
      { id: 2, full_name: 'Tim Hoffmann', state: 'A' },
    ],
    staff: [{ id: 9, full_name: 'Alex Muster', state: null }],
  }
}

describe('AttendanceManager', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    servicesApi.getAttendanceBoard.mockImplementation(async () => ({ data: board() }))
  })
  afterEach(() => vi.useRealTimers())

  it('shows open people first with named, labelled status buttons', async () => {
    const wrapper = mount(AttendanceManager, { props: { serviceId: 5 }, global })
    await flushPromises()
    expect(wrapper.text()).toContain('1 von 2 erfasst')
    const rows = wrapper.findAll('.person')
    expect(rows.length).toBe(1)
    const group = rows[0]!.get('[role="group"]')
    expect(group.attributes('aria-label')).toBe('Anwesenheit von Lena Weber')
    expect(group.findAll('button').map(b => b.text())).toEqual(['Anwesend', 'Entschuldigt', 'Fehlt'])
    expect(group.findAll('button').every(b => b.attributes('aria-pressed') === 'false')).toBe(true)
    wrapper.unmount()
  })

  it('shows the answers of the staff and offers declined ones as excused (issue #57)', async () => {
    servicesApi.getAttendanceBoard.mockResolvedValue({ data: { members: [], staff: [
      { id: 9, full_name: 'Alex Muster', state: null, response: 'no' },
      { id: 10, full_name: 'Bea Beispiel', state: null, response: 'yes' },
      { id: 11, full_name: 'Cem Can', state: 'A', response: 'no' },
    ] } })
    const wrapper = mount(AttendanceManager, { props: { serviceId: 5, fixedKind: 'staff' }, global })
    await flushPromises()
    expect(wrapper.findAll('.person').map(row => row.get('.status-badge').text())).toEqual(['Abgesagt', 'Zugesagt'])
    expect(wrapper.get('.takeover').text()).toBe('1 Absage als entschuldigt übernehmen')
    await wrapper.get('.takeover').trigger('click')
    expect(wrapper.emitted('takeover')).toHaveLength(1)
    wrapper.unmount()
  })

  it('keeps a just-marked person visible to correct a mis-tap and reports the save', async () => {
    let resolveSave!: (value: unknown) => void
    servicesApi.updateAttendanceBoard.mockImplementation(() => new Promise((resolve) => { resolveSave = resolve }))
    servicesApi.getAttendanceBoard
      .mockResolvedValueOnce({ data: board() })
      .mockResolvedValue({ data: { ...board(), members: [{ id: 1, full_name: 'Lena Weber', state: 'A' }, board().members[1]] } })
    const wrapper = mount(AttendanceManager, { props: { serviceId: 5 }, global })
    await flushPromises()
    await wrapper.get('.person [role="group"] button').trigger('click')
    expect(wrapper.get('.save-state').text()).toBe('Speichert …')
    resolveSave({ data: { state: 'A' } })
    await flushPromises()
    expect(servicesApi.updateAttendanceBoard).toHaveBeenCalledWith(5, { kind: 'member', person_id: 1, state: 'A', expected_state: null })
    expect(wrapper.get('.save-state').text()).toBe('Gespeichert')
    expect(wrapper.findAll('.person').length).toBe(1)
    expect(wrapper.get('.person button[aria-pressed="true"]').text()).toBe('Anwesend')
    await wrapper.findAll('.segmented button')[0]!.trigger('click')
    expect(wrapper.findAll('.person').length).toBe(0)
    expect(wrapper.text()).toContain('Alle Anwesenheiten sind erfasst.')
    wrapper.unmount()
  })

  it('locks a member recorded as staff and leaves them out of the open count (PORTAL-04.4)', async () => {
    servicesApi.getAttendanceBoard.mockImplementation(async () => ({ data: {
      members: [
        { id: 1, full_name: 'Lena Weber', state: null, linked_staff_id: 9 },
        { id: 2, full_name: 'Tim Hoffmann', state: 'A' },
      ],
      staff: [{ id: 9, full_name: 'Lena Weber', state: 'A', linked_member_id: 1 }],
    } }))
    const wrapper = mount(AttendanceManager, { props: { serviceId: 5 }, global })
    await flushPromises()
    expect(wrapper.text()).toContain('1 von 1 erfasst')
    expect(wrapper.text()).toContain('Offen (0)')
    expect(wrapper.text()).toContain('Alle Anwesenheiten sind erfasst.')
    await wrapper.findAll('.segmented button')[1]!.trigger('click')
    const lena = wrapper.get('.person--elsewhere')
    expect(lena.get('.person__linked').text()).toBe('Als Betreuer/in erfasst – zählt hier nicht')
    expect(lena.get('.person__state').text()).toBe('im Team')
    expect(lena.findAll('[role="group"] button').every((b) => b.attributes('disabled') !== undefined)).toBe(true)
    await lena.get('[role="group"] button').trigger('click')
    expect(servicesApi.updateAttendanceBoard).not.toHaveBeenCalled()
    wrapper.unmount()
  })

  it('offers to move the entry when the other list was filled meanwhile (PORTAL-04.4)', async () => {
    servicesApi.getAttendanceBoard.mockImplementation(async () => ({ data: {
      members: [{ id: 1, full_name: 'Lena Weber', state: null, linked_staff_id: 9 }],
      staff: [{ id: 9, full_name: 'Lena Weber', state: null, linked_member_id: 1 }],
    } }))
    servicesApi.updateAttendanceBoard
      .mockRejectedValueOnce({ response: { status: 409, data: { code: 'counted_as_other', recorded_as: 'staff' } } })
      .mockResolvedValueOnce({ data: { state: 'A' } })
    const wrapper = mount(AttendanceManager, { props: { serviceId: 5 }, global })
    await flushPromises()
    expect(wrapper.get('.person__linked').text()).toBe('Auch im Team gelistet')
    await wrapper.get('.person [role="group"] button').trigger('click')
    await flushPromises()
    expect(toastAdd).not.toHaveBeenCalled()
    const dialog = confirmRequire.mock.calls[0]![0]
    expect(dialog.message).toContain('nur einmal')
    dialog.accept()
    await flushPromises()
    expect(servicesApi.updateAttendanceBoard).toHaveBeenLastCalledWith(5, { kind: 'member', person_id: 1, state: 'A', expected_state: null, replace_linked: true })
    wrapper.unmount()
  })

  it('rolls back and says so when saving fails', async () => {
    servicesApi.updateAttendanceBoard.mockRejectedValue({ response: { status: 409 } })
    const wrapper = mount(AttendanceManager, { props: { serviceId: 5 }, global })
    await flushPromises()
    await wrapper.get('.person [role="group"] button').trigger('click')
    await flushPromises()
    expect(wrapper.get('.save-state').text()).toBe('Nicht gespeichert')
    expect(wrapper.get('.person [role="group"] button').attributes('aria-pressed')).toBe('false')
    expect(toastAdd).toHaveBeenCalledWith(expect.objectContaining({ severity: 'error' }))
    wrapper.unmount()
  })
})

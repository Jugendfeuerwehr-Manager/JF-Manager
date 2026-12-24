import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import { staffAudienceApi } from '@/api/staffAudience'
import ParticipationDefaultsCard from '../molecules/ParticipationDefaultsCard.vue'
import StaffCirclesCard from '../molecules/StaffCirclesCard.vue'

vi.mock('@/api/staffAudience', () => ({ staffAudienceApi: { defaults: vi.fn(), saveDefaults: vi.fn(), choices: vi.fn(), createCircle: vi.fn(), updateCircle: vi.fn() } }))
vi.mock('@/stores/departments', () => ({ useDepartmentsStore: () => ({ activeDepartmentId: 2 }) }))
const api = vi.mocked(staffAudienceApi)
const values = (over = {}) => ({
  mode: 'opt_out', registration_offset_h: 48, cancellation_offset_h: 2, waitlist_mode: 'auto', urgent_notice_h: 24, staff_request: false,
  staff_response_offset_h: 48, decline_reason_required: false, reminders_open: [], reminders_start: [], quiet_from: '21:00', quiet_until: '08:00', ...over,
})
const overview = (org = true) => ({
  organization: { own: false, effective: values(), editable: org, version: 0 },
  departments: [{ id: 2, name: 'Mitte', own: false, effective: values(), editable: true, version: 0 }],
})
const mountCard = async (component: typeof ParticipationDefaultsCard | typeof StaffCirclesCard) => {
  const wrapper = mount(component as typeof ParticipationDefaultsCard, { global: { plugins: [PrimeVue], stubs: { teleport: true } } })
  await flushPromises()
  return wrapper
}

describe('defaults and circles (issue #57)', () => {
  beforeEach(() => { setActivePinia(createPinia()); vi.resetAllMocks() })

  it('lets a department leave the organisation defaults and return to them', async () => {
    api.defaults.mockResolvedValue({ data: overview(false) } as never)
    const wrapper = await mountCard(ParticipationDefaultsCard)
    // Planners of one department start there; the values are locked until they want their own.
    expect(wrapper.get<HTMLSelectElement>('#defaults-scope').element.value).toBe('2')
    expect(wrapper.text()).toContain('Es gelten die Werte der Organisation.')
    const checks = () => wrapper.findAll<HTMLInputElement>('input[type="checkbox"]')
    await checks()[0]!.setValue(true)
    await checks()[1]!.setValue(true)
    await wrapper.get('#defaults-open-add').setValue('24')
    const saved = overview(false)
    saved.departments[0] = { ...saved.departments[0]!, own: true, version: 1, effective: values({ staff_request: true, reminders_open: [24] }) }
    api.saveDefaults.mockResolvedValue({ data: saved } as never)
    await wrapper.get('form').trigger('submit')
    await flushPromises()
    expect(api.saveDefaults).toHaveBeenCalledWith(2, values({ staff_request: true, reminders_open: [24] }), 0)
    expect(wrapper.text()).toContain('Gespeichert')
    await checks()[0]!.setValue(false)
    await wrapper.get('form').trigger('submit')
    expect(api.saveDefaults).toHaveBeenLastCalledWith(2, null, 1)
  })

  it('stays away from accounts that plan nothing', async () => {
    api.defaults.mockRejectedValue({ response: { status: 403, data: {} } })
    const wrapper = await mountCard(ParticipationDefaultsCard)
    expect(wrapper.text()).toBe('')
  })

  it('explains the built-in circle and archives an own one with its version', async () => {
    api.defaults.mockResolvedValue({ data: overview() } as never)
    const circle = { id: 5, department: 2, name: 'Führung', users: [1, 99], roles: [], is_default: false, archived: false, version: 3, member_ids: [1] }
    api.choices.mockResolvedValue({ data: { circles: [circle], default_member_ids: [1, 2], default_right: '', people: [{ id: 1, name: 'Anna' }, { id: 2, name: 'Bert' }], roles: [] } } as never)
    await mountCard(ParticipationDefaultsCard)
    const wrapper = await mountCard(StaffCirclesCard)
    expect(wrapper.text()).toContain('Standardkreis „Betreuende“: 2 Personen')
    api.updateCircle.mockResolvedValue({ data: circle } as never)
    await wrapper.get('button[aria-label="Führung archivieren"]').trigger('click')
    expect(api.updateCircle).toHaveBeenCalledWith(5, { name: 'Führung', users: [1], roles: [], is_default: false, archived: true, version: 3 })
  })
})

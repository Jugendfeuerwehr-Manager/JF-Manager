import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import { departmentCalendarApi } from '@/api/duties'
import { useDepartmentCalendarStore } from '@/stores/calendarSubscriptions'
import { useDepartmentsStore } from '@/stores/departments'
import DepartmentCalendarDialog from '../DepartmentCalendarDialog.vue'

const { confirmRequire } = vi.hoisted(() => ({ confirmRequire: vi.fn() }))
vi.mock('primevue/useconfirm', () => ({ useConfirm: () => ({ require: confirmRequire }) }))
vi.mock('@/api/duties', () => ({
  calendarApi: {},
  departmentCalendarApi: { overview: vi.fn(), create: vi.fn(), revoke: vi.fn() },
}))
const api = vi.mocked(departmentCalendarApi)
const entry = { id: 4, name: 'Monitor', created_at: '2026-12-01T10:00:00Z', last_used_at: null, created_by_name: 'Jana Krüger' }

async function render(active: number | null, over = {}) {
  api.overview.mockResolvedValue({ data: { enabled: true, max: 10, unused_days: 180, subscriptions: [entry], ...over } } as never)
  const departments = useDepartmentsStore()
  departments.departments = [{ id: 1, name: 'Mitte' }, { id: 2, name: 'Nord' }] as never
  departments.activeDepartmentId = active
  const wrapper = mount(DepartmentCalendarDialog, {
    props: { visible: true },
    global: { plugins: [PrimeVue], stubs: { AppDialog: { template: '<div><slot /></div>' }, Select: { name: 'Select', props: ['modelValue'], emits: ['update:modelValue'], template: '<span class="select" />' } } },
  })
  await flushPromises()
  return wrapper
}

describe('DepartmentCalendarDialog', () => {
  beforeEach(() => { localStorage.clear(); setActivePinia(createPinia()); vi.resetAllMocks() })

  it('creates a link for the active department and keeps the address out of the store', async () => {
    const wrapper = await render(1)
    expect(api.overview).toHaveBeenCalledWith(1)
    expect(wrapper.text()).toContain('von Jana Krüger')
    api.create.mockResolvedValue({ data: { ...entry, id: 5, url: 'https://jf.example/api/v1/calendar/geheim.ics' } } as never)
    await wrapper.get('#calendar-name').setValue('Fahrzeughalle')
    await wrapper.get('form').trigger('submit')
    await flushPromises()
    expect(api.create).toHaveBeenCalledWith(1, 'Fahrzeughalle')
    expect(wrapper.get<HTMLInputElement>('.secret__url').element.value).toContain('geheim.ics')
    expect(wrapper.find('.open-app').exists()).toBe(false)
    expect(JSON.stringify(useDepartmentCalendarStore().$state)).not.toContain('geheim')
  })

  it('asks for the department first when all departments are shown', async () => {
    const wrapper = await render(null)
    expect(api.overview).not.toHaveBeenCalled()
    wrapper.getComponent({ name: 'Select' }).vm.$emit('update:modelValue', 2)
    await flushPromises()
    expect(api.overview).toHaveBeenCalledWith(2)
  })

  it('revokes in the department after a confirmation', async () => {
    const wrapper = await render(1)
    api.revoke.mockResolvedValue({} as never)
    await wrapper.get('button[aria-label="Kalender-Link Monitor widerrufen"]').trigger('click')
    expect(api.revoke).not.toHaveBeenCalled()
    await confirmRequire.mock.calls[0]![0].accept()
    expect(api.revoke).toHaveBeenCalledWith(1, 4)
  })

  it('says where to switch it on', async () => {
    const wrapper = await render(1, { enabled: false, subscriptions: [] })
    expect(wrapper.text()).toContain('Einstellungen → Dienste')
    expect(wrapper.find('form').exists()).toBe(false)
  })
})

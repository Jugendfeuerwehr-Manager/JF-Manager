import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import { calendarApi } from '@/api/duties'
import { useCalendarSubscriptionsStore } from '@/stores/calendarSubscriptions'
import CalendarSubscriptions from '../CalendarSubscriptions.vue'

const { confirmRequire } = vi.hoisted(() => ({ confirmRequire: vi.fn() }))
vi.mock('primevue/useconfirm', () => ({ useConfirm: () => ({ require: confirmRequire }) }))
vi.mock('@/api/duties', () => ({ calendarApi: { overview: vi.fn(), create: vi.fn(), revoke: vi.fn() } }))
const api = vi.mocked(calendarApi)
const URL = 'https://jf.example/api/v1/calendar/geheim.ics'
const entry = { id: 4, name: 'Handy', created_at: '2026-12-01T10:00:00Z', last_used_at: null }

async function render(over = {}) {
  api.overview.mockResolvedValue({ data: { enabled: true, max: 10, unused_days: 180, subscriptions: [], ...over } } as never)
  const wrapper = mount(CalendarSubscriptions, { global: { plugins: [PrimeVue] } })
  await flushPromises()
  return wrapper
}

describe('CalendarSubscriptions (CAL-01)', () => {
  beforeEach(() => { setActivePinia(createPinia()); vi.resetAllMocks(); localStorage.clear(); sessionStorage.clear() })

  it('shows the address once and keeps it out of store and browser storage', async () => {
    const wrapper = await render()
    api.create.mockResolvedValue({ data: { ...entry, url: URL } } as never)
    await wrapper.get('#calendar-name').setValue('Handy')
    await wrapper.get('form').trigger('submit')
    await flushPromises()
    expect(wrapper.get<HTMLInputElement>('.secret__url').element.value).toBe(URL)
    expect(wrapper.text()).toContain('Behandle sie wie ein Passwort.')
    expect(wrapper.get('.open-app').attributes('href')).toBe('webcal://jf.example/api/v1/calendar/geheim.ics')
    expect(JSON.stringify(useCalendarSubscriptionsStore().$state)).not.toContain('geheim')
    expect(JSON.stringify([{ ...localStorage }, { ...sessionStorage }])).not.toContain('geheim')
    await wrapper.findAll('button').find(b => b.text() === 'Fertig')!.trigger('click')
    expect(wrapper.html()).not.toContain('geheim')
    expect(wrapper.text()).toContain('noch nie abgerufen')
  })

  it('revokes after a confirmation', async () => {
    const wrapper = await render({ subscriptions: [entry] })
    api.revoke.mockResolvedValue({} as never)
    await wrapper.get('button[aria-label="Kalender-Abo Handy widerrufen"]').trigger('click')
    expect(api.revoke).not.toHaveBeenCalled()
    await confirmRequire.mock.calls[0]![0].accept()
    await flushPromises()
    expect(api.revoke).toHaveBeenCalledWith(4)
    expect(wrapper.find('.list').exists()).toBe(false)
  })

  it('offers no new subscription while the organisation has switched it off, but still revokes', async () => {
    const wrapper = await render({ enabled: false, subscriptions: [entry] })
    expect(wrapper.text()).toContain('ausgeschaltet')
    expect(wrapper.find('form').exists()).toBe(false)
    expect(wrapper.find('.list button').exists()).toBe(true)
  })
})

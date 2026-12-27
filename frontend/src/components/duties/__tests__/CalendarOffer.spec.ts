import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import { calendarApi } from '@/api/duties'
import CalendarOffer from '../CalendarOffer.vue'

vi.mock('@/api/duties', () => ({ calendarApi: { overview: vi.fn() } }))
const api = vi.mocked(calendarApi)
const entry = { id: 4, name: 'Handy', created_at: '2026-12-01T10:00:00Z', last_used_at: null }

async function render(over = {}) {
  api.overview.mockResolvedValue({ data: { enabled: true, max: 10, unused_days: 180, subscriptions: [], ...over } } as never)
  const wrapper = mount(CalendarOffer, {
    global: {
      plugins: [PrimeVue],
      stubs: {
        Dialog: { props: ['visible'], template: '<div v-if="visible" class="dialog"><slot /></div>' },
        CalendarSubscriptions: { template: '<div class="abo" />' },
      },
    },
  })
  await flushPromises()
  return wrapper
}

describe('CalendarOffer', () => {
  beforeEach(() => { setActivePinia(createPinia()); vi.clearAllMocks() })

  it('opens the subscription dialog from the own services', async () => {
    const wrapper = await render()
    expect(wrapper.find('.abo').exists()).toBe(false)
    expect(wrapper.get('button').text()).toBe('Kalender abonnieren')
    await wrapper.get('button').trigger('click')
    expect(wrapper.find('.abo').exists()).toBe(true)
  })

  it('leads to the existing subscriptions', async () => {
    const wrapper = await render({ subscriptions: [entry] })
    expect(wrapper.text()).toContain('1 Kalender-Abo ist eingerichtet.')
    expect(wrapper.get('button').text()).toBe('Kalender-Abos verwalten')
  })

  it('stays hidden while the organisation has switched it off', async () => {
    const wrapper = await render({ enabled: false, subscriptions: [entry] })
    expect(wrapper.find('section').exists()).toBe(false)
  })
})

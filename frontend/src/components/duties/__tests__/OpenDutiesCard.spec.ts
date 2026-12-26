import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { dutiesApi } from '@/api/duties'
import { useDutiesStore } from '@/stores/duties'
import OpenDutiesCard from '../OpenDutiesCard.vue'

vi.mock('@/api/duties', () => ({ dutiesApi: { list: vi.fn() } }))
const times = { start_time: '19:00:00', end_time: '21:00:00', place: '' }
const duty = (id: number, date: string, over = {}) => ({ id, title: `Dienst ${id}`, date, ...times, state: 'open', may_answer: true, overdue: false, closes_at: '2027-01-10T17:00:00Z', ...over })
const own = (id: number, date: string) => ({ id, title: `Lager ${id}`, date, ...times, closes_at: null })

async function render(duties: unknown[], member_open: unknown[]) {
  vi.mocked(dutiesApi.list).mockResolvedValue({ data: { duties, member_open, open_count: 0 } } as never)
  const wrapper = mount(OpenDutiesCard, { global: { stubs: { RouterLink: { props: ['to'], template: '<a :href="to"><slot /></a>' } } } })
  await useDutiesStore().fetchDuties()
  await flushPromises()
  return wrapper
}

describe('OpenDutiesCard', () => {
  beforeEach(() => { setActivePinia(createPinia()); vi.clearAllMocks() })

  it('lists open answers as staff and as a member by date', async () => {
    const wrapper = await render([duty(1, '2027-01-20'), duty(2, '2027-01-11', { state: 'yes' })], [own(5, '2027-01-12')])
    expect(wrapper.get('h2').text()).toBe('2 Rückmeldungen offen')
    expect(wrapper.findAll('li a').map(a => a.attributes('href'))).toEqual(['/ich/dienste', '/ich/dienste/1'])
    expect(wrapper.findAll('li')[0]!.text()).toContain('Lager 5')
    expect(wrapper.findAll('li')[0]!.find('.open-duties__until').exists()).toBe(false)
    expect(wrapper.find('.open-duties__more').exists()).toBe(false)
  })

  it('names how many more there are', async () => {
    const wrapper = await render([duty(1, '2027-01-20'), duty(2, '2027-01-21')], [own(5, '2027-01-12'), own(6, '2027-01-13'), own(7, '2027-01-14')])
    expect(wrapper.findAll('li')).toHaveLength(3)
    expect(wrapper.get('.open-duties__more').text()).toBe('und 2 weitere')
  })

  it('stays away when everything is answered', async () => {
    const wrapper = await render([duty(1, '2027-01-20', { state: 'no' })], [])
    expect(wrapper.find('section').exists()).toBe(false)
  })
})

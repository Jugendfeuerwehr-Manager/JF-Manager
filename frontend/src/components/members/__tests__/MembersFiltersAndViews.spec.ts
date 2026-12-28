import { describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'
import PrimeVue from 'primevue/config'
import MembersViewMenu from '../molecules/MembersViewMenu.vue'
import QualificationsFilter from '../molecules/QualificationsFilter.vue'
import type { MemberColumn, MemberTableFilters, MemberTableView } from '@/types/memberTable'

const options = [{ value: '3', label: 'Erste Hilfe' }, { value: '7', label: 'Funk' }]
const column: MemberColumn = { key: 'qualifications', label: 'Alle', group: 'Qualifikationen', icon: '', filter: { kind: 'qualifications', options } }

describe('QualificationsFilter', () => {
  const open = (filters: MemberTableFilters) => mount(QualificationsFilter, { props: { column, options, filters }, global: { plugins: [PrimeVue] } })
  const last = (wrapper: ReturnType<typeof open>) => wrapper.emitted('update:filters')?.at(-1)?.[0]

  it('collects several qualifications and leaves other filters alone', async () => {
    const wrapper = open({ status: '1', qualifications: '3' })
    await wrapper.findAll('input[type="checkbox"]')[1]!.setValue(true)
    expect(last(wrapper)).toEqual({ status: '1', qualifications: '3,7' })
  })

  it('combines them with an expiry window and ignores half-typed days', async () => {
    const wrapper = open({ qualifications: '3,7', 'qualifications.match': 'all', 'qualifications.state': 'expiring' })
    const days = wrapper.get('input[type="number"]')
    await days.setValue('60')
    expect(last(wrapper)).toEqual({ qualifications: '3,7', 'qualifications.match': 'all', 'qualifications.state': 'expiring', 'qualifications.days': '60' })
    await days.setValue('')
    expect(wrapper.emitted('update:filters')).toHaveLength(1)
    expect(wrapper.text()).toContain('Bitte 1 bis 730 Tage angeben')
  })

  it('drops the match and the days once they mean nothing', async () => {
    const wrapper = open({ qualifications: '3,7', 'qualifications.match': 'all', 'qualifications.state': 'expiring', 'qualifications.days': '60' })
    await wrapper.findAll('input[type="checkbox"]')[1]!.setValue(false)
    expect(last(wrapper)).toEqual({ qualifications: '3', 'qualifications.state': 'expiring', 'qualifications.days': '60' })
    await wrapper.findAll('input[type="radio"]')[0]!.setValue(true)
    expect(last(wrapper)).not.toHaveProperty('qualifications.days')
  })

  it('offers the chosen qualifications as columns', async () => {
    const wrapper = open({ qualifications: '3,7' })
    await wrapper.findAll('button').find((button) => button.text() === 'Als Spalten zeigen')!.trigger('click')
    expect(wrapper.emitted('show-columns')).toEqual([[['qualification.3', 'qualification.7']]])
  })
})

describe('MembersViewMenu', () => {
  const view = (extra: Partial<MemberTableView>): MemberTableView => ({
    key: '5', name: 'Planung', builtIn: false, shared: false, icon: '', data: { columns: [], filters: {}, sortField: 'lastname', sortOrder: 1 }, ...extra,
  })
  const open = async (current: MemberTableView, canShare: boolean) => {
    const wrapper = mount(MembersViewMenu, {
      props: { views: [current], current, changed: true, saving: false, error: null, canShare, scopeName: '„Mitte“' },
      global: { plugins: [PrimeVue], stubs: { teleport: true, transition: false } },
    })
    await wrapper.get('[aria-label="Ansicht speichern"]').trigger('click')
    return wrapper
  }

  it('offers sharing only to those who may', async () => {
    expect((await open(view({}), false)).text()).not.toContain('freigeben')
    const wrapper = await open(view({}), true)
    expect(wrapper.text()).toContain('Für alle in „Mitte“ freigeben')
    await wrapper.get('#member-view-name').setValue('Mittwoch')
    await wrapper.get('#member-view-shared').setValue(true)
    await wrapper.get('form').trigger('submit')
    expect(wrapper.emitted('create')?.[0]?.slice(0, 2)).toEqual(['Mittwoch', true])
  })

  it('lets readers save a changed shared view only as their own', async () => {
    expect((await open(view({ shared: true }), false)).text()).not.toContain('aktualisieren')
    expect((await open(view({ shared: true }), true)).text()).toContain('„Planung“ für alle aktualisieren')
  })
})

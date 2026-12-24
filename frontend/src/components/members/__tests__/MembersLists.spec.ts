import { describe, expect, it, vi } from 'vitest'
import { mount } from '@vue/test-utils'
import PrimeVue from 'primevue/config'
import Tooltip from 'primevue/tooltip'
import MembersMobileList from '../organisms/MembersMobileList.vue'
import MembersTable from '../organisms/MembersTable.vue'
import type { Member } from '@/types/members'
import type { MemberColumn } from '@/types/memberTable'

vi.mock('@/composables/usePrivateMedia', () => ({ usePrivateMedia: () => ({ value: undefined }) }))

function member(overrides: Partial<Member> = {}): Member {
  return {
    id: 1, name: 'Lena', lastname: 'Weber', full_name: 'Lena Weber', birthday: '2014-03-14', age: 12,
    email: '', street: '', zip_code: '', city: '', phone: '', mobile: '', notes: '', joined: null,
    identityCardNumber: '', canSwimm: true, gender: '', status: { id: 1, name: 'Aktiv', color: '#16a34a' } as Member['status'],
    groups: [{ id: 2, name: 'Gruppe B' }] as Member['groups'], storage_location: null, avatar: null, avatar_url: null,
    parents: [
      { id: 7, name: 'Daniel', lastname: 'Weber', full_name: 'Daniel Weber', phone: '', mobile: '' },
      { id: 8, name: 'Katrin', lastname: 'Weber', full_name: 'Katrin Weber', phone: '', mobile: '0171 1234567' },
    ] as Member['parents'],
    has_alert: false, department_ids: [1], ...overrides,
  }
}

function column(key: string, extra: Partial<MemberColumn> = {}): MemberColumn {
  return { key, label: key, group: 'Person', icon: 'pi pi-user', ...extra }
}
const columns = [column('age', { sortField: 'age' }), column('group'), column('status')]

const global = { plugins: [PrimeVue], directives: { tooltip: Tooltip } }

describe('MembersMobileList', () => {
  it('opens a member on tap and calls the first reachable parent', async () => {
    const wrapper = mount(MembersMobileList, { props: { members: [member()], loading: false, rows: 20, totalRecords: 1, columns }, global })
    const call = wrapper.get('a.member-row__call')
    expect(call.attributes('href')).toBe('tel:01711234567')
    expect(call.attributes('aria-label')).toBe('Katrin Weber anrufen (Kontakt von Lena Weber)')
    expect(wrapper.text()).toContain('12 J. · Gruppe B')
    expect(wrapper.text()).toContain('Aktiv')
    await wrapper.get('button.member-row__main').trigger('click')
    expect(wrapper.emitted('view')?.[0]).toEqual([member()])
  })

  it('offers no call without a number and keeps destructive actions off the list', () => {
    const wrapper = mount(MembersMobileList, { props: { members: [member({ parents: [] })], loading: false, rows: 20, totalRecords: 1, columns }, global })
    expect(wrapper.find('a.member-row__call').exists()).toBe(false)
    expect(wrapper.find('[aria-label*="löschen"]').exists()).toBe(false)
  })
})

describe('MembersTable', () => {
  window.matchMedia ??= ((query: string) => ({ matches: false, media: query, addEventListener() {}, removeEventListener() {} })) as unknown as typeof window.matchMedia

  it('names each row action and shows group and status as text', () => {
    const wrapper = mount(MembersTable, { props: { members: [member({ has_alert: true })], loading: false, first: 0, rows: 20, totalRecords: 1, columns }, global })
    expect(wrapper.find('[aria-label="Lena Weber bearbeiten"]').exists()).toBe(true)
    expect(wrapper.find('[aria-label="Lena Weber löschen"]').exists()).toBe(true)
    expect(wrapper.text()).toContain('Gruppe B')
    expect(wrapper.text()).toContain('Aktiv')
    expect(wrapper.text()).toContain('Teilnahme prüfen')
  })

  it('ticks and clears only the current page with the header checkbox', async () => {
    const elsewhere = member({ id: 9 })
    const members = [member(), member({ id: 2 })]
    const wrapper = mount(MembersTable, {
      props: { members, loading: false, first: 0, rows: 20, totalRecords: 3, columns, selectable: true, selection: [elsewhere] },
      global,
    })
    await wrapper.get('thead input[type="checkbox"]').setValue(true)
    expect(wrapper.emitted('update:selection')?.[0]).toEqual([[elsewhere, ...members]])
    await wrapper.setProps({ selection: [elsewhere, ...members] })
    await wrapper.get('thead input[type="checkbox"]').setValue(false)
    expect(wrapper.emitted('update:selection')?.at(-1)).toEqual([[elsewhere]])
  })
})

describe('chosen columns', () => {
  it('moves the age into its own column and drops it when hidden', () => {
    const mountWith = (shown: MemberColumn[]) =>
      mount(MembersTable, { props: { members: [member()], loading: false, first: 0, rows: 20, totalRecords: 1, columns: shown }, global })
    expect(mountWith(columns).text()).not.toContain('12 Jahre')
    expect(mountWith([column('group')]).text()).toContain('12 Jahre')
  })

  it('reorders columns by dragging a header onto another', async () => {
    const wrapper = mount(MembersTable, { props: { members: [member()], loading: false, first: 0, rows: 20, totalRecords: 1, columns }, global })
    const headers = wrapper.findAll('th[draggable="true"]')
    expect(headers).toHaveLength(3)
    await headers[2]!.trigger('dragstart')
    await headers[0]!.trigger('dragover')
    expect(wrapper.findAll('th[draggable="true"]')[0]!.classes()).toContain('drop-before')
    await headers[0]!.trigger('drop')
    expect(wrapper.emitted('reorder')).toEqual([[['status', 'age', 'group']]])
  })

  it('tells missing, inherited and hidden qualifications apart', () => {
    const first = column('qualification.3', { include: 'qualifications' })
    const text = (qualifications: Member['qualifications']) =>
      mount(MembersMobileList, { props: { members: [member({ qualifications })], loading: false, rows: 20, totalRecords: 1, columns: [first] }, global }).text()
    expect(text([])).toContain('fehlt')
    expect(text(null)).toContain('keine Einsicht')
    expect(text([{ type: 3, name: 'Truppmann', state: 'valid', date_expires: null, via: 'Truppführer', held: false }])).toContain('durch Truppführer')
    expect(text([{ type: 3, name: 'Truppmann', state: 'expired', date_expires: '2024-01-31', via: null, held: true }])).toContain('abgelaufen')
  })
})

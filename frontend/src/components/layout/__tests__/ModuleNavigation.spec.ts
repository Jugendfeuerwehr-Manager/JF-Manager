vi.mock('@/api', () => ({ default: { get: vi.fn().mockResolvedValue({ data: {} }) } }))
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { mount } from '@vue/test-utils'
import { nextTick } from 'vue'
import ModuleNavigation from '../ModuleNavigation.vue'
import { useClientConfiguration } from '@/composables/useClientConfiguration'
const { auth } = vi.hoisted(() => ({ auth: { isOrgWide: true, hasPerm: vi.fn(), linkedPerson: { member: false, children: false } } }))
vi.mock('@/stores/auth', () => ({ useAuthStore: () => auth }))
const { inbox } = vi.hoisted(() => ({ inbox: { counts: { open_tasks: 0, unread_notices: 0, total: 0, by_category: {} as Record<string, number> } } }))
vi.mock('@/stores/inbox', () => ({ useInboxStore: () => inbox }))
const { duties } = vi.hoisted(() => ({ duties: { duties: [] as unknown[], openCount: 0 } }))
vi.mock('@/stores/duties', () => ({ useDutiesStore: () => duties }))
const route = vi.hoisted(() => ({ path: '/members/42' }))
vi.mock('vue-router', () => ({ useRoute: () => route }))
import { useSidebarWidth } from '@/composables/useSidebarWidth'
function render() { return mount(ModuleNavigation, { global: { stubs: { RouterLink: { props: ['to'], template: '<a :href="to"><slot /></a>' } } } }) }
const hrefs = (wrapper: ReturnType<typeof render>) => wrapper.findAll('a').map(link => link.attributes('href'))
describe('Module navigation', () => {
  beforeEach(() => { route.path = '/members/42'; useSidebarWidth().setNarrow(false); duties.duties = []; duties.openCount = 0; inbox.counts.total = 0; inbox.counts.by_category = {}; auth.isOrgWide = true; auth.linkedPerson = { member: false, children: false }; auth.hasPerm.mockReset().mockReturnValue(true) })
  it('lists one entry per area and the pages of the open one', () => {
    const wrapper = render()
    expect(wrapper.findAll('.area').map(link => link.attributes('href'))).toEqual(['/', '/eingang', '/members', '/aufnahme/antraege', '/servicebook', '/inventory', '/emails/compose', '/settings'])
    expect(wrapper.findAll('.pages a').map(link => link.attributes('href'))).toEqual(['/members', '/parents', '/groups', '/lists', '/mitglieder/jahresmeldung', '/portal-verwaltung'])
    expect(wrapper.get('.pages a[href="/members"]').attributes('aria-current')).toBe('page')
    expect(wrapper.get('a[href="/"]').attributes('aria-current')).toBeUndefined()
  })
  it.each([
    ['/inventory', '/inventory'], ['/inventory/lending', '/inventory/lending'], ['/inventory/categories', '/inventory/items'],
    ['/orders/12/edit', '/orders'], ['/inventory/orders', '/orders'], ['/inventur/3/scan', '/inventur'],
  ])('marks the page %s belongs to', (path, entry) => {
    route.path = path
    expect(render().findAll('.pages [aria-current="page"]').map(link => link.attributes('href'))).toEqual([entry])
  })
  it('opens the pages of another area beside the bar only when the mouse rests there', async () => {
    vi.useFakeTimers()
    const wrapper = render()
    const material = wrapper.get('.area[href="/inventory"]')
    const enter = async (pointerType: string, wait: number) => {
      material.element.dispatchEvent(Object.assign(new Event('pointerenter'), { pointerType, clientX: 0, clientY: 0 }))
      vi.advanceTimersByTime(wait)
      await nextTick()
    }
    await enter('touch', 1000)
    expect(wrapper.find('.flyout').exists()).toBe(false)
    await enter('mouse', 100)
    expect(wrapper.find('.flyout').exists()).toBe(false)
    await enter('mouse', 150)
    expect(wrapper.get('.flyout').text()).toContain('Bestellungen')
    window.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }))
    await nextTick()
    expect(wrapper.find('.flyout').exists()).toBe(false)
    vi.useRealTimers()
  })
  it('keeps the names in the narrow bar and shows the pages after a click', async () => {
    const wrapper = render()
    await wrapper.get('button[aria-label="Leiste schmal machen"]').trigger('click')
    expect(wrapper.find('.pages').exists()).toBe(false)
    const members = wrapper.get('.area[href="/members"]')
    expect(members.text()).toBe('Mitglieder')
    await members.trigger('click')
    expect(wrapper.get('.flyout').text()).toContain('Eltern')
  })
  it('keeps the menu open while a page transition covers the bar', async () => {
    vi.useFakeTimers()
    try {
      const wrapper = render()
      await wrapper.get('button[aria-label="Leiste schmal machen"]').trigger('click')
      await wrapper.get('.area[href="/members"]').trigger('click')
      const leave = Object.assign(new MouseEvent('pointerleave', { relatedTarget: document.documentElement }), { pointerType: 'mouse' })
      wrapper.get('nav').element.dispatchEvent(leave)
      await vi.advanceTimersByTimeAsync(5000)
      expect(wrapper.find('.flyout').exists()).toBe(true)
      // The transition is over and the mouse is somewhere else.
      document.body.dispatchEvent(new MouseEvent('pointerover', { bubbles: true }))
      await vi.advanceTimersByTimeAsync(400)
      expect(wrapper.find('.flyout').exists()).toBe(false)
    } finally { vi.useRealTimers() }
  })

  it('shows no fire brigade area while its modules are off, as shipped', () => {
    const links = hrefs(render())
    for (const path of ['/einsaetze', '/einweisungen', '/geraete', '/werkstaetten', '/unfallmeldungen', '/adressbuch', '/mitglieder/ehrungen', '/verwaltung/mpf', '/roles/mpf']) expect(links).not.toContain(path)
  })
  it('lists the fire brigade modules in one area and folds the entries behind tabs', () => {
    const { modules } = useClientConfiguration()
    const before = { ...modules }
    try {
      Object.assign(modules, { equipment: true, operations: true, briefings: true, accidents: true, mpf: true })
      route.path = '/einweisungen'
      let wrapper = render()
      expect(wrapper.findAll('.pages a').map(link => link.attributes('href'))).toEqual(['/einsaetze', '/unfallmeldungen', '/geraete', '/werkstaetten'])
      expect(wrapper.get('.pages [aria-current="page"]').attributes('href')).toBe('/einsaetze')
      expect(hrefs(wrapper)).toContain('/verwaltung/mpf')
      expect(hrefs(wrapper)).not.toContain('/roles/mpf')
      // Without the main entry the folded page stands on its own, so nobody loses access.
      modules.operations = false
      wrapper = render()
      expect(wrapper.findAll('.pages a').map(link => link.attributes('href'))).toEqual(['/einweisungen', '/unfallmeldungen', '/geraete', '/werkstaetten'])
      auth.hasPerm.mockImplementation(permission => permission === 'departments.can_assign_roles')
      expect(hrefs(render())).toContain('/roles/mpf')
    } finally { Object.assign(modules, before) }
  })

  it('filters modules by current permissions', () => {
    auth.isOrgWide = false
    auth.hasPerm.mockImplementation(permission => permission === 'view_member')
    const wrapper = render()
    expect(wrapper.findAll('a').map(link => link.attributes('href'))).toEqual(['/', '/eingang', '/members', '/settings/people'])
    expect(wrapper.get('a[href="/members"]').attributes('aria-current')).toBe('page')
  })
  it('organization visibility alone does not expose subject or administration modules', () => {
    auth.isOrgWide = true
    auth.hasPerm.mockReturnValue(false)
    const wrapper = render()
    expect(wrapper.findAll('a').map(link => link.attributes('href'))).toEqual(['/', '/eingang', '/settings/people'])
  })
  it('names the entry "Meine Rechte" when there is nothing else to set', () => {
    auth.hasPerm.mockReturnValue(false)
    expect(render().get('a[href="/settings/people"]').text()).toBe('Meine Rechte')
    auth.hasPerm.mockImplementation(permission => permission === 'departments.can_delegate_roles')
    expect(render().get('a[href="/settings"]').text()).toBe('Einstellungen')
  })
  it('exposes configuration for a global category right without organization-wide subject access', () => {
    auth.isOrgWide = false
    auth.hasPerm.mockImplementation(permission => permission === 'settings_manager.view_email_settings')
    const wrapper = render()
    expect(wrapper.findAll('a').map(link => link.attributes('href'))).toEqual(['/', '/eingang', '/settings'])
  })
  it('shows the own area only for confirmed links (PORTAL-04.3)', () => {
    auth.hasPerm.mockReturnValue(false)
    expect(render().find('a[href="/ich/dienste"]').exists()).toBe(false)
    auth.linkedPerson = { member: true, children: false }
    route.path = '/ich/daten'
    expect(hrefs(render())).toEqual(['/', '/eingang', '/ich/dienste', '/ich/dienste', '/ich/daten', '/settings/people'])
    auth.linkedPerson = { member: false, children: true }
    expect(hrefs(render())).toEqual(['/', '/eingang', '/ich/kinder', '/settings/people'])
  })
  it('offers "Meine Dienste" to staff who are asked without an own member record (issue #57)', () => {
    auth.hasPerm.mockReturnValue(false)
    duties.duties = [{ id: 1 }]
    duties.openCount = 1
    const wrapper = render()
    expect(wrapper.findAll('a').map(link => link.attributes('href')).slice(0, 3)).toEqual(['/', '/eingang', '/ich/dienste'])
    expect(wrapper.get('a[href="/ich/dienste"] .sr-only').text()).toBe(', 1 Rückmeldung offen')
  })
  it('leaves out what a shared entry must not show', () => {
    auth.hasPerm.mockImplementation(permission => permission === 'admissions.view_admissiontextblock')
    expect(hrefs(render())).toEqual(['/', '/eingang', '/aufnahme/textbausteine', '/settings/people'])
  })
  it('opens the settings for the log only with access to the whole organisation', () => {
    auth.hasPerm.mockImplementation(permission => permission === 'members.view_event')
    expect(hrefs(render())).toContain('/settings')
    auth.isOrgWide = false
    expect(hrefs(render())).toContain('/settings/people')
  })
  it('shows the inbox counter only when something is open', async () => {
    expect(render().find('.nav-badge').exists()).toBe(false)
    inbox.counts.total = 4
    const link = render().get('a[href="/eingang"]')
    expect(link.get('.nav-badge').text()).toBe('4')
    expect(link.get('.nav-badge').attributes('aria-hidden')).toBe('true')
    // The link is announced as "Eingang, 4 offen" (label plus hidden sentence, no repeated name).
    expect(link.get('.sr-only').text()).toBe(', 4 offen')
  })
  it('shows open change requests at Portal with an accessible label', () => {
    expect(render().find('a[href="/portal-verwaltung"] .nav-badge').exists()).toBe(false)
    inbox.counts.by_category = { requests: 2 }
    const link = render().get('a[href="/portal-verwaltung"]')
    expect(link.get('.nav-badge').text()).toBe('2')
    expect(link.get('.nav-badge').attributes('aria-hidden')).toBe('true')
    expect(link.get('.sr-only').text()).toBe(', 2 offene Anträge')
    inbox.counts.by_category = { requests: 1 }
    expect(render().get('a[href="/portal-verwaltung"] .sr-only').text()).toBe(', 1 offener Antrag')
  })
  it('shows what waits in a closed area at its entry', () => {
    route.path = '/training'
    inbox.counts.by_category = { requests: 2 }
    const area = render().get('.area[href="/members"]')
    expect(area.get('.nav-badge').text()).toBe('2')
    expect(area.get('.sr-only').text()).toBe(', 2 offene Anträge')
  })
})

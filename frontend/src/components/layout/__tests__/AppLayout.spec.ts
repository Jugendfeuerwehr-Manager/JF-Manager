import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { mount } from '@vue/test-utils'
import { nextTick, reactive } from 'vue'
import AppLayout from '../AppLayout.vue'
import { useClientConfiguration } from '@/composables/useClientConfiguration'
import { useWorkspaceNavigation } from '@/composables/useWorkspaceNavigation'

const { auth, sessionTimeout } = vi.hoisted(() => ({
  auth: { canAccessModule: vi.fn(() => true), hasPerm: vi.fn((_permission: string) => true), isOrgWide: true, user: {}, linkedPerson: { member: false, children: false }, logout: vi.fn() },
  sessionTimeout: vi.fn(),
}))
const { inbox } = vi.hoisted(() => ({ inbox: { counts: { total: 0, by_category: {} }, startPolling: vi.fn(), stopPolling: vi.fn() } }))
vi.mock('@/stores/inbox', () => ({ useInboxStore: () => inbox }))
const { duties } = vi.hoisted(() => ({ duties: { duties: [], fetchDuties: vi.fn() } }))
vi.mock('@/stores/duties', () => ({ useDutiesStore: () => duties }))
const { search } = vi.hoisted(() => ({ search: { visible: false, open: vi.fn(), close: vi.fn() } }))
vi.mock('@/stores/search', () => ({ useSearchStore: () => search }))
const { settings } = vi.hoisted(() => ({ settings: { navGroups: [] as unknown[] } }))
vi.mock('@/stores/settings', () => ({ useSettingsStore: () => settings }))
vi.mock('@/stores/auth', () => ({ useAuthStore: () => auth }))
vi.mock('@/stores/departments', () => ({ useDepartmentsStore: () => ({ activeDepartmentId: 1, departments: [{ id: 1 }] }) }))
vi.mock('@/composables/useAppSettings', () => ({ useAppSettings: () => ({ websiteTitle: 'JF-Manager' }) }))
vi.mock('@/composables/useTheme', () => ({ useTheme: () => ({ themeMode: { value: 'light' }, setMode: vi.fn() }) }))
vi.mock('@/composables/useSessionTimeout', () => ({ useSessionTimeout: sessionTimeout }))
const route = vi.hoisted(() => ({ path: '/members', params: {} as Record<string, string>, meta: {} as Record<string, unknown> }))
vi.mock('@/router/preload', () => ({ preloadModules: vi.fn() }))
vi.mock('vue-router', () => ({ useRoute: () => reactive(route), useRouter: () => ({ push: vi.fn() }) }))

const stubs = {
  StaffNotificationBell: { template: '<button class="bell-stub" />' },
  GlobalSearch: { template: '<div />' },
  AppTopbar: { template: '<div class="topbar-stub" />' },
  SettingsNavigation: { emits: ['modules'], template: '<nav class="settings-nav-stub"><button @click="$emit(\'modules\')" /></nav>' },
  ModuleNavigation: { template: '<nav class="module-nav-stub" />' },
  DepartmentSwitcher: { props: { compact: Boolean }, template: '<div class="dept-stub" :data-compact="compact" />' },
  QuickModuleDialog: { props: ['visible'], template: '<div class="quick-stub" :data-open="visible" />' },
  AppConfirmDialog: { props: ['group'], template: '<div class="confirm-stub" :data-group="group" />' },
  Menu: { template: '<div />' },
  RouterLink: { props: ['to'], template: '<a :href="to"><slot /></a>' },
  RouterView: { template: '<div />' },
}

function renderAt(width: number) {
  Object.defineProperty(window, 'innerWidth', { configurable: true, value: width })
  return mount(AppLayout, { global: { stubs } })
}

describe('App layout shell', () => {
  beforeEach(() => { useClientConfiguration().modules.equipment = true })
  afterEach(() => {
    vi.clearAllMocks()
    route.path = '/members'
    route.meta = {}
    route.params = {}
    useWorkspaceNavigation().setNavHidden(false)
  })

  it('shows the active department directly in the mobile toolbar', () => {
    const wrapper = renderAt(390)
    const toolbar = wrapper.get('.mobile-toolbar')
    expect(toolbar.find('.dept-stub[data-compact="true"]').exists()).toBe(true)
    expect(wrapper.find('.bottom-bar a[href="/members"]').attributes('aria-current')).toBe('page')
    expect(wrapper.find('.desktop-sidebar').exists()).toBe(false)
    expect(toolbar.find('.bell-stub').exists()).toBe(true)
    // Scan-Knopf für Geräte & PSA (Kamera) direkt in der Kopfleiste
    expect(toolbar.find('button[aria-label="Stück scannen"]').exists()).toBe(true)
  })

  it('has no scan button while Geräte & PSA is off, as shipped', () => {
    useClientConfiguration().modules.equipment = false
    expect(renderAt(390).get('.mobile-toolbar').find('button[aria-label="Stück scannen"]').exists()).toBe(false)
  })

  it('keeps a permanent navigation on desktop', () => {
    const wrapper = renderAt(1440)
    expect(wrapper.find('.topbar-stub').exists()).toBe(true)
    expect(wrapper.find('.desktop-sidebar .module-nav-stub').exists()).toBe(true)
    expect(wrapper.find('.mobile-toolbar').exists()).toBe(false)
  })

  it('shows the settings in the sidebar while they are open, and brings the modules back', async () => {
    settings.navGroups = [{ label: 'Zugang', topics: [{ key: 'people' }, { key: 'roles' }] }]
    route.path = '/settings/general'
    const wrapper = renderAt(1440)
    expect(wrapper.find('.desktop-sidebar .settings-nav-stub').exists()).toBe(true)
    expect(wrapper.find('.desktop-sidebar .module-nav-stub').exists()).toBe(false)
    await wrapper.get('.settings-nav-stub button').trigger('click')
    expect(wrapper.find('.desktop-sidebar .module-nav-stub').exists()).toBe(true)
  })

  it('keeps the modules when the settings only hold the own rights', () => {
    settings.navGroups = [{ label: 'Zugang', topics: [{ key: 'people' }] }]
    route.path = '/settings/people'
    expect(renderAt(1440).find('.desktop-sidebar .module-nav-stub').exists()).toBe(true)
  })

  it('keeps the session expiry warning and the skip link', () => {
    const wrapper = renderAt(1440)
    expect(sessionTimeout).toHaveBeenCalledOnce()
    expect(wrapper.find('.confirm-stub[data-group="session-timeout"]').exists()).toBe(true)
    expect(wrapper.get('.skip-link').attributes('href')).toBe('#main-content')
  })

  it('builds a detail page anew for another record, so it never shows the previous one', async () => {
    reactive(route).params = { id: '1' }
    const wrapper = renderAt(1440)
    const page = () => wrapper.get('.layout-content > div').element
    const first = page()
    reactive(route).meta = { wide: true }
    await nextTick()
    expect(page()).toBe(first)
    reactive(route).params = { id: '2' }
    await nextTick()
    expect(page()).not.toBe(first)
  })

  it('lets workspace views hide the desktop navigation but never other pages', () => {
    useWorkspaceNavigation().setNavHidden(true)
    expect(renderAt(1440).find('.desktop-sidebar').exists()).toBe(true)

    route.path = '/training/sessions/7/plan'
    route.meta = { workspace: true, fullWidth: true }
    const wrapper = renderAt(1440)
    expect(wrapper.find('.desktop-sidebar').exists()).toBe(false)
    expect(wrapper.get('.layout-wrapper').classes()).toContain('layout-wrapper--nav-hidden')
    expect(wrapper.get('.layout-content').classes()).toContain('layout-content--full-width')
  })

  it('keeps the settings inside the normal page frame', () => {
    route.path = '/settings/general'
    const classes = renderAt(1440).get('.layout-content').classes()
    expect(classes).not.toContain('layout-content--full-width')
    expect(classes).not.toContain('layout-content--wide')
  })

  it('lifts the content width cap only for wide routes', () => {
    expect(renderAt(1920).get('.layout-content').classes()).not.toContain('layout-content--wide')
    route.path = '/training'
    route.meta = { wide: true }
    const classes = renderAt(1920).get('.layout-content').classes()
    expect(classes).toContain('layout-content--wide')
    expect(classes).not.toContain('layout-content--full-width')
  })

  it('opens the search from the bottom bar', async () => {
    const wrapper = renderAt(390)
    const buttons = wrapper.findAll('.bottom-bar button')
    expect(buttons.map(button => button.text())).toEqual(['Suche', 'Menü'])
    await buttons[0]!.trigger('click')
    expect(search.open).toHaveBeenCalledOnce()
  })

  it('opens the menu above the page, which cannot be reached meanwhile', async () => {
    const wrapper = renderAt(390)
    const button = wrapper.get('[aria-controls="mobile-menu"]')
    expect(wrapper.find('#mobile-menu').exists()).toBe(false)
    await button.trigger('click')
    expect(button.attributes('aria-expanded')).toBe('true')
    expect(wrapper.get('main').attributes()).toHaveProperty('inert')
    await wrapper.get('#mobile-menu').trigger('keydown', { key: 'Escape' })
    expect(wrapper.find('#mobile-menu').exists()).toBe(false)
  })

  it('names the area above the page: always on phones, on wide screens only on the entries themselves', () => {
    expect(renderAt(1440).find('.area-line').exists()).toBe(false)
    route.path = '/parents'
    expect(renderAt(1440).get('.area-line').text()).toBe('Mitglieder')
    route.path = '/parents/7/edit'
    expect(renderAt(1440).find('.area-line').exists()).toBe(false)
    expect(renderAt(390).get('.area-line').attributes('aria-label')).toBe('Bereich Mitglieder, im Menü zeigen')
    route.path = '/'
    expect(renderAt(390).find('.area-line').exists()).toBe(false)
  })

  it('opens the search with Ctrl or Cmd + K, but not over an open dialog', () => {
    const wrapper = renderAt(1440)
    const press = (init: KeyboardEventInit) => window.dispatchEvent(new KeyboardEvent('keydown', { key: 'k', cancelable: true, ...init }))
    press({})
    expect(search.open).not.toHaveBeenCalled()
    press({ ctrlKey: true })
    press({ metaKey: true })
    expect(search.open).toHaveBeenCalledTimes(2)
    document.body.insertAdjacentHTML('beforeend', '<div role="dialog" aria-modal="true"></div>')
    press({ ctrlKey: true })
    expect(search.open).toHaveBeenCalledTimes(2)
    document.querySelector('[role="dialog"]')?.remove()
    wrapper.unmount()
  })
})

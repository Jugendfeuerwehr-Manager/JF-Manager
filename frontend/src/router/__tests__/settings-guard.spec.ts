import { beforeEach, describe, expect, it, vi } from 'vitest'

const { auth, settings } = vi.hoisted(() => ({
  auth: {
    isAuthenticated: true, isPortalAccount: false, mfaSetupRequired: false, isOrgWide: true, user: {},
    initialize: async () => undefined, hasPerm: () => true,
  },
  settings: {
    general: null as object | null, hasPermissions: false, loading: false, canViewAnySettings: true,
    canViewCategory: vi.fn(() => false), fetchPermissions: vi.fn(), fetchCategorySettings: vi.fn(),
  },
}))
const stub = vi.hoisted(() => () => ({ default: { template: '<div><RouterView /></div>' } }))
vi.mock('@/stores/auth', () => ({ useAuthStore: () => auth }))
vi.mock('@/stores/settings', () => ({ useSettingsStore: () => settings }))
vi.mock('@/components/layout/AppLayout.vue', stub)
vi.mock('@/views/DashboardView.vue', stub)
vi.mock('@/views/MembersView.vue', stub)
vi.mock('@/views/ParentsView.vue', stub)

describe('router guard and the general settings', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    Object.assign(settings, { general: null, hasPermissions: false, loading: false })
  })

  it('opens the page without waiting for them', async () => {
    settings.fetchPermissions.mockReturnValue(new Promise(() => {}))
    const { default: router } = await import('@/router')
    await router.push('/members')
    expect(router.currentRoute.value.path).toBe('/members')
    expect(settings.fetchPermissions).toHaveBeenCalledOnce()
  })

  it('does not ask again on every page when the account may not see them', async () => {
    settings.hasPermissions = true
    const { default: router } = await import('@/router')
    await router.push('/parents')
    await router.push('/members')
    expect(settings.fetchPermissions).not.toHaveBeenCalled()
  })
})

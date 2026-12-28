import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import PrimeVue from 'primevue/config'
import PersonAccount from '../organisms/PersonAccount.vue'
import type { AdminUserDetail } from '@/types/admin'

const { admin, auth, toastAdd, confirmRequire } = vi.hoisted(() => ({
  admin: { resetUserMfa: vi.fn(), updateUser: vi.fn() },
  auth: { user: { id: 1, is_superuser: true }, hasPerm: () => true },
  toastAdd: vi.fn(),
  confirmRequire: vi.fn(),
}))
vi.mock('@/stores/admin', () => ({ useAdminStore: () => admin }))
vi.mock('@/stores/auth', () => ({ useAuthStore: () => auth }))
vi.mock('primevue/useconfirm', () => ({ useConfirm: () => ({ require: confirmRequire }) }))
vi.mock('primevue/usetoast', () => ({ useToast: () => ({ add: toastAdd }) }))

const mfa = { enabled: true, totp: true, passkeys: 1, ui_reset_allowed: true, reset_blocker: null }

function render(user: Partial<AdminUserDetail>) {
  const base = { id: 7, username: 'betreuer', full_name: 'Kim Beispiel', is_active: true, is_superuser: false, mfa }
  return mount(PersonAccount, {
    props: { user: { ...base, ...user } as unknown as AdminUserDetail },
    global: { plugins: [PrimeVue], stubs: { UserDetailForm: true } },
  })
}
const button = (wrapper: ReturnType<typeof render>, label: string) => wrapper.findAll('button').find(entry => entry.text() === label)

describe('PersonAccount', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    confirmRequire.mockImplementation((options: { accept: () => Promise<void> }) => options.accept())
  })

  it('resets the second factor of an ordinary account after confirmation', async () => {
    admin.resetUserMfa.mockResolvedValue({ enabled: false })
    const wrapper = render({})
    expect(wrapper.text()).toContain('Aktiv: Authenticator-App, 1 Passkey.')
    await button(wrapper, 'Zurücksetzen')!.trigger('click')
    await flushPromises()
    expect(confirmRequire).toHaveBeenCalled()
    expect(admin.resetUserMfa).toHaveBeenCalledWith(7)
    expect(toastAdd).toHaveBeenCalledWith(expect.objectContaining({ severity: 'success' }))
    expect(wrapper.emitted('changed')).toHaveLength(1)
  })

  it('points to the console for administrative accounts', () => {
    const wrapper = render({ mfa: { ...mfa, ui_reset_allowed: false, reset_blocker: 'console_only' } })
    expect(wrapper.text()).toContain('jfctl admin reset-mfa --user betreuer')
    expect(button(wrapper, 'Zurücksetzen')).toBeUndefined()
  })

  it('locks an account after confirmation but never the own one', async () => {
    admin.updateUser.mockResolvedValue({})
    await button(render({}), 'Sperren')!.trigger('click')
    await flushPromises()
    expect(admin.updateUser).toHaveBeenCalledWith(7, { is_active: false })
    const own = render({ id: 1 })
    expect(button(own, 'Sperren')!.attributes('disabled')).toBeDefined()
    expect(button(own, 'Konto entfernen')).toBeUndefined()
  })
})

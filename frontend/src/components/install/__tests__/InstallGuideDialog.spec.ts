import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { ref } from 'vue'
import PrimeVue from 'primevue/config'
import InstallGuideDialog from '../organisms/InstallGuideDialog.vue'

const { auth, pwa } = vi.hoisted(() => ({
  auth: { user: null as null | { install_guide_seen: string[] }, updateProfile: vi.fn() },
  pwa: { standalone: null as unknown as { value: boolean } },
}))
vi.mock('@/stores/auth', () => ({ useAuthStore: () => auth }))
vi.mock('@/utils/pwa', () => {
  pwa.standalone = ref(false)
  return { pwaSupported: true, standalone: pwa.standalone, installPrompt: ref(null), installApp: vi.fn() }
})

async function open(seen: string[]) {
  auth.user = { install_guide_seen: seen }
  const wrapper = mount(InstallGuideDialog, { global: { plugins: [PrimeVue], stubs: { teleport: true } } })
  await flushPromises()
  return wrapper
}

describe('InstallGuideDialog', () => {
  beforeEach(() => {
    auth.updateProfile.mockReset().mockResolvedValue(undefined)
    pwa.standalone.value = false
  })

  it('shows once per device type and remembers it on closing', async () => {
    const wrapper = await open(['ios'])
    expect(wrapper.text()).toContain('JF-Manager als App nutzen')
    expect(auth.updateProfile).not.toHaveBeenCalled()
    await wrapper.findAll('button').find(b => b.text() === 'Schließen')!.trigger('click')
    expect(auth.updateProfile).toHaveBeenCalledWith({ install_guide_seen: ['desktop'] })
  })

  it('stays closed when this device type was shown before', async () => {
    const wrapper = await open(['desktop'])
    expect(wrapper.text()).toBe('')
    expect(auth.updateProfile).not.toHaveBeenCalled()
  })

  it('only marks the device when the installed app runs', async () => {
    pwa.standalone.value = true
    const wrapper = await open([])
    expect(wrapper.text()).toBe('')
    expect(auth.updateProfile).toHaveBeenCalledWith({ install_guide_seen: ['desktop'] })
  })
})

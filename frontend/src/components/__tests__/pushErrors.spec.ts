import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import { AxiosError, type AxiosResponse } from 'axios'
import api from '@/api'
import { useAuthStore } from '@/stores/auth'
import type { UserInfo } from '@/types/api'

vi.mock('@/api', () => ({ default: { get: vi.fn(), post: vi.fn(), delete: vi.fn() }, onSessionProblem: vi.fn() }))
vi.mock('@/utils/pwa', () => ({
  pushOwner: vi.fn().mockReturnValue(null),
  rememberedPushChoice: vi.fn().mockReturnValue(null),
  rememberDevicePush: vi.fn(),
  forgetDevicePush: vi.fn(),
  discardForeignDevicePush: vi.fn(),
  pwaSupported: true,
  standalone: false,
  installPrompt: null,
  installApp: vi.fn(),
  endDevicePush: vi.fn(),
  getWorker: vi.fn().mockResolvedValue({
    pushManager: {
      getSubscription: vi.fn().mockResolvedValue(null),
      subscribe: vi.fn().mockResolvedValue({ toJSON: () => ({ endpoint: 'https://push.example.org/device' }) }),
    },
  }),
}))

// The store reads browser support once, when it is created.
vi.stubGlobal('PushManager', class {})
vi.stubGlobal('Notification', { requestPermission: vi.fn().mockResolvedValue('granted') })
const { default: DeviceSettings } = await import('../DeviceSettings.vue')
const { default: PortalPushCard } = await import('../portal/PortalPushCard.vue')

function badRequest(data: unknown) {
  return new AxiosError('Request failed with status code 400', 'ERR_BAD_REQUEST', undefined, undefined, {
    status: 400,
    data,
  } as AxiosResponse)
}

describe.each([
  ['DeviceSettings', DeviceSettings, 'Mitteilungen aktivieren'],
  ['PortalPushCard', PortalPushCard, 'Push aktivieren'],
])('%s (#101)', (_name, component, label) => {
  beforeEach(() => {
    vi.mocked(api.get).mockResolvedValue({ data: { enabled: true, public_key: 'AAAA' } })
  })

  it.each([
    [{ endpoint: ['Kein unterstützter HTTPS-Push-Dienst.'] }, 'Kein unterstützter HTTPS-Push-Dienst.'],
    [{ detail: 'Bitte Push neu aktivieren.' }, 'Bitte Push neu aktivieren.'],
  ])('shows why the server rejected the device', async (data, message) => {
    vi.mocked(api.post).mockRejectedValue(badRequest(data))
    const pinia = createPinia()
    setActivePinia(pinia)
    useAuthStore().user = { id: 7 } as UserInfo
    const wrapper = mount(component, { global: { plugins: [pinia, PrimeVue] } })
    await flushPromises()

    await wrapper.findAll('button').find((button) => button.text() === label)!.trigger('click')
    await flushPromises()

    expect(wrapper.text()).toContain(message)
    expect(wrapper.text()).not.toContain('status code')
  })
})

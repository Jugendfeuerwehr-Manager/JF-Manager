import { beforeEach, describe, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'
import { pushApi } from '@/api/push'
import { useAuthStore } from '@/stores/auth'
import { useDevicePushStore } from '@/stores/devicePush'
import type { UserInfo } from '@/types/api'
import { endDevicePush, pushOwner, rememberDevicePush, rememberedPushChoice } from '@/utils/pwa'

vi.mock('@/api/push', () => ({
  pushApi: { config: vi.fn(), status: vi.fn(), subscribe: vi.fn(), unsubscribe: vi.fn(), test: vi.fn() },
}))

const KEY = 'AQID' // bytes 1, 2, 3
const CHOICE = { services: true, orders: false, requests: false, participation: true }

/** The browser's side: one subscription at most. */
const device = {
  current: null as null | ReturnType<typeof subscription>,
  subscribe: vi.fn(),
}
function subscription(endpoint: string, key = [1, 2, 3]) {
  return {
    endpoint,
    options: { applicationServerKey: new Uint8Array(key).buffer },
    toJSON: () => ({ endpoint }),
    unsubscribe: vi.fn(async () => { device.current = null; return true }),
  }
}
const permission = { permission: 'granted', requestPermission: vi.fn() }
const answer = (data: unknown) => ({ data }) as never

// Support and service worker are read while the module loads.
vi.hoisted(() => {
  Object.defineProperty(window, 'isSecureContext', { configurable: true, value: true })
  Object.defineProperty(navigator, 'serviceWorker', { configurable: true, value: {} })
})

describe('push on this device', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.clearAllMocks()
    localStorage.clear()
    device.current = null
    device.subscribe.mockImplementation(async () => (device.current = subscription('https://push/new')))
    const worker = { pushManager: { getSubscription: async () => device.current, subscribe: device.subscribe } }
    Object.assign(navigator.serviceWorker, {
      register: async () => worker, ready: Promise.resolve(worker), getRegistration: async () => worker,
    })
    permission.permission = 'granted'
    permission.requestPermission.mockResolvedValue('granted')
    vi.stubGlobal('Notification', permission)
    vi.stubGlobal('PushManager', class {})
    vi.mocked(pushApi.config).mockResolvedValue(answer({ enabled: true, public_key: KEY }))
    vi.mocked(pushApi.status).mockResolvedValue(answer({ subscribed: true, ...CHOICE }))
    vi.mocked(pushApi.subscribe).mockResolvedValue(answer({ subscribed: true }))
  })

  it('comes back with the earlier selection after signing out and in again', async () => {
    rememberDevicePush(7, CHOICE)
    device.current = subscription('https://push/old')
    await endDevicePush()
    expect(device.current).toBeNull()

    await useDevicePushStore().restore(7)

    expect(pushApi.subscribe).toHaveBeenCalledWith({ endpoint: 'https://push/new' }, CHOICE)
    expect(useDevicePushStore().subscribed).toBe(true)
  })

  it('leaves a working subscription alone and keeps its selection for later', async () => {
    localStorage.setItem('pushOwner', '7') // set up before the selection was kept
    device.current = subscription('https://push/old')

    await useDevicePushStore().restore(7)

    expect(pushApi.subscribe).not.toHaveBeenCalled()
    expect(rememberedPushChoice()).toEqual(CHOICE)
  })

  it('registers the device again when the server dropped it', async () => {
    rememberDevicePush(7, CHOICE)
    device.current = subscription('https://push/old')
    vi.mocked(pushApi.status).mockResolvedValue(answer({ subscribed: false, services: true, orders: true, requests: true, participation: true }))

    await useDevicePushStore().restore(7)

    expect(device.subscribe).not.toHaveBeenCalled()
    expect(pushApi.subscribe).toHaveBeenCalledWith({ endpoint: 'https://push/old' }, CHOICE)
  })

  it('replaces a subscription of a former server key', async () => {
    rememberDevicePush(7, CHOICE)
    const old = device.current = subscription('https://push/old', [9, 9, 9])

    await useDevicePushStore().restore(7)

    expect(old.unsubscribe).toHaveBeenCalled()
    expect(pushApi.subscribe).toHaveBeenCalledWith({ endpoint: 'https://push/new' }, CHOICE)
  })

  it('stays off for another account and ends the former subscription', async () => {
    rememberDevicePush(3, CHOICE)
    device.current = subscription('https://push/old')

    await useDevicePushStore().restore(7)

    expect(device.current).toBeNull()
    expect(pushOwner()).toBeNull()
    expect(pushApi.subscribe).not.toHaveBeenCalled()
  })

  it('stays off after switching it off on purpose', async () => {
    rememberDevicePush(7, CHOICE)
    device.current = subscription('https://push/old')
    const push = useDevicePushStore()

    await push.disable()
    await push.restore(7)

    expect(pushApi.unsubscribe).toHaveBeenCalledWith('https://push/old')
    expect(pushApi.subscribe).not.toHaveBeenCalled()
    expect(push.needsTap).toBe(false)
  })

  it('asks for a tap when the browser insists on one, then subscribes', async () => {
    rememberDevicePush(7, CHOICE)
    useAuthStore().user = { id: 7 } as UserInfo
    device.subscribe.mockRejectedValueOnce(new DOMException('gesture', 'NotAllowedError'))
    const push = useDevicePushStore()

    await push.restore(7)
    expect(push.needsTap).toBe(true)

    await push.enable()
    expect(push.needsTap).toBe(false)
    expect(pushApi.subscribe).toHaveBeenCalledWith({ endpoint: 'https://push/new' }, CHOICE)
  })

  it('does not ask again after declining, and never when notifications are blocked', async () => {
    rememberDevicePush(7, CHOICE)
    permission.permission = 'default'
    const push = useDevicePushStore()
    await push.restore(7)
    expect(push.needsTap).toBe(true)
    push.decline()
    await push.restore(7)
    expect(push.needsTap).toBe(false)

    rememberDevicePush(7, CHOICE)
    permission.permission = 'denied'
    await push.restore(7)
    expect(push.needsTap).toBe(false)
    expect(device.subscribe).not.toHaveBeenCalled()
  })

  it('tries again at the next start when the server is unreachable', async () => {
    rememberDevicePush(7, CHOICE)
    vi.mocked(pushApi.config).mockRejectedValueOnce(new Error('offline'))
    const push = useDevicePushStore()

    await push.restore(7)
    expect(push.needsTap).toBe(false)
    expect(pushOwner()).toBe('7')

    await push.restore(7)
    expect(push.subscribed).toBe(true)
  })
})

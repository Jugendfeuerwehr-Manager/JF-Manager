import { defineStore } from 'pinia'
import { ref } from 'vue'
import { pushApi } from '@/api/push'
import { useAuthStore } from '@/stores/auth'
import type { PushChoice } from '@/types/push'
import {
  discardForeignDevicePush, endDevicePush, forgetDevicePush, getWorker, pushOwner, pwaSupported,
  rememberDevicePush, rememberedPushChoice,
} from '@/utils/pwa'

const ALL_NEWS: PushChoice = { services: true, orders: true, requests: true, participation: true }

function decodeKey(value: string) {
  const padded = value.replace(/-/g, '+').replace(/_/g, '/') + '='.repeat((4 - value.length % 4) % 4)
  return Uint8Array.from(atob(padded), character => character.charCodeAt(0))
}

/** False only if the browser names another key; old browsers do not tell. */
function usesKey(subscription: PushSubscription, key: Uint8Array) {
  const current = subscription.options?.applicationServerKey
  if (!current) return true
  const bytes = new Uint8Array(current)
  return bytes.length === key.length && bytes.every((byte, index) => byte === key[index])
}

/** Push on this device: switched on and off in the profile, brought back after signing in (#132). */
export const useDevicePushStore = defineStore('devicePush', () => {
  const supported = ref(pwaSupported && 'PushManager' in window && 'Notification' in window)
  const enabled = ref(false)
  const subscribed = ref(false)
  const choice = ref<PushChoice>({ ...ALL_NEWS })
  /** Push was on here, but the browser only brings it back after a tap. */
  const needsTap = ref(false)
  let publicKey = ''
  let restoring: Promise<void> = Promise.resolve()

  async function currentSubscription() {
    return (await getWorker()).pushManager.getSubscription()
  }

  async function readState() {
    const { data: config } = await pushApi.config()
    enabled.value = config.enabled
    publicKey = config.public_key
    subscribed.value = false
    choice.value = rememberedPushChoice() ?? { ...ALL_NEWS }
    if (!config.enabled) return
    const subscription = await currentSubscription()
    if (!subscription || !usesKey(subscription, decodeKey(publicKey))) return
    const { data: { subscribed: known, ...saved } } = await pushApi.status(subscription.endpoint)
    if (!known) return
    subscribed.value = true
    choice.value = saved
  }

  async function subscribe(userId: number, selected: PushChoice) {
    const worker = await getWorker()
    const key = decodeKey(publicKey)
    let subscription = await worker.pushManager.getSubscription()
    if (subscription && (pushOwner() !== String(userId) || !usesKey(subscription, key))) {
      await subscription.unsubscribe()
      subscription = null
    }
    subscription ??= await worker.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: key })
    await pushApi.subscribe(subscription.toJSON(), selected)
    rememberDevicePush(userId, selected)
    choice.value = { ...selected }
    subscribed.value = true
    needsTap.value = false
  }

  async function bringBack(userId: number) {
    await discardForeignDevicePush(userId)
    // Without an owner push was never on here, or it was switched off on purpose.
    if (!supported.value || pushOwner() === null || Notification.permission === 'denied') return
    await readState()
    if (!enabled.value) return
    if (subscribed.value) {
      rememberDevicePush(userId, choice.value)
      return
    }
    if (Notification.permission !== 'granted') {
      needsTap.value = true
      return
    }
    try {
      await subscribe(userId, choice.value)
    } catch (error) {
      // Other failures (offline, server) are tried again at the next start.
      if (error instanceof DOMException && error.name === 'NotAllowedError') needsTap.value = true
    }
  }

  /** After signing in and at every start: a lost subscription of the same account comes back. */
  function restore(userId: number) {
    restoring = bringBack(userId).catch(() => { /* tried again at the next start */ })
    return restoring
  }

  /** State for the profile. */
  async function load() {
    await restoring
    if (supported.value) await readState()
  }

  /** Call directly from a tap: browsers ask for the permission only then. */
  async function enable(selected: PushChoice = choice.value) {
    const userId = useAuthStore().user?.id
    if (!supported.value || userId === undefined) return
    if (await Notification.requestPermission() !== 'granted') {
      throw new Error('Mitteilungen sind nicht erlaubt. Du kannst dies in den Browser-Einstellungen ändern.')
    }
    await subscribe(userId, selected)
  }

  async function disable() {
    const subscription = await currentSubscription()
    if (subscription) await pushApi.unsubscribe(subscription.endpoint)
    decline()
    await endDevicePush()
    subscribed.value = false
  }

  /** Push stays off; the hint does not come back. */
  function decline() {
    forgetDevicePush()
    needsTap.value = false
  }

  async function sendTest() {
    await pushApi.test((await currentSubscription())?.endpoint)
  }

  return { supported, enabled, subscribed, choice, needsTap, restore, load, enable, disable, decline, sendTest }
})

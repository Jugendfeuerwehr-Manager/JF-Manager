import { ref } from 'vue'
import type { PushChoice } from '@/types/push'

interface InstallPrompt extends Event {
  prompt(): Promise<void>
  userChoice: Promise<{ outcome: 'accepted' | 'dismissed' }>
}
export const installPrompt = ref<InstallPrompt | null>(null)
/** Runs as installed app, not in a browser tab. Whether it is installed elsewhere on the device stays unknown. */
export const standalone = ref(
  (window.matchMedia?.('(display-mode: standalone)')?.matches ?? false)
  || (navigator as { standalone?: boolean }).standalone === true,
)
export const pwaSupported = 'serviceWorker' in navigator && window.isSecureContext
let registration: Promise<ServiceWorkerRegistration> | undefined

export function registerPwa() {
  window.addEventListener('beforeinstallprompt', (event) => {
    event.preventDefault()
    installPrompt.value = event as InstallPrompt
  })
  window.addEventListener('appinstalled', () => {
    installPrompt.value = null
    standalone.value = true
  })
  if (pwaSupported) {
    registration = navigator.serviceWorker.register('/sw.js', { updateViaCache: 'none' })
    registration.catch(() => { /* profile shows registration errors when requested */ })
  }
}

export async function getWorker() {
  if (!pwaSupported) throw new Error('Die Web-App benötigt HTTPS und einen unterstützten Browser.')
  await (registration ?? navigator.serviceWorker.register('/sw.js'))
  return Promise.race([
    navigator.serviceWorker.ready,
    new Promise<never>((_, reject) => setTimeout(() => reject(new Error('Die Web-App konnte nicht gestartet werden. Bitte Seite neu laden.')), 10000)),
  ])
}

/** Number on the app icon; 0 removes it. Browsers without the API (Android, Firefox) ignore it. */
export function showAppBadge(count: number) {
  if (!('setAppBadge' in navigator)) return
  void navigator.setAppBadge(count).catch(() => { /* not installed or not allowed */ })
}

const OWNER_KEY = 'pushOwner'
const CHOICE_KEY = 'pushChoice'

/** The account that switched push on here; survives signing out, so signing in again restores it (#132). */
export function pushOwner(): string | null {
  return localStorage.getItem(OWNER_KEY)
}

export function rememberDevicePush(userId: number, choice: PushChoice) {
  localStorage.setItem(OWNER_KEY, String(userId))
  localStorage.setItem(CHOICE_KEY, JSON.stringify(choice))
}

/** Push stays off here until somebody switches it on again. */
export function forgetDevicePush() {
  localStorage.removeItem(OWNER_KEY)
  localStorage.removeItem(CHOICE_KEY)
}

/** What was selected on this device; null for devices set up before it was kept. */
export function rememberedPushChoice(): PushChoice | null {
  try {
    return JSON.parse(localStorage.getItem(CHOICE_KEY) ?? 'null') as PushChoice | null
  } catch {
    return null
  }
}

/** Ends this device's subscription and returns its former endpoint; the owner stays remembered. */
export async function endDevicePush(): Promise<string | undefined> {
  if (!pwaSupported) return undefined
  const worker = await navigator.serviceWorker.getRegistration('/')
  const subscription = await worker?.pushManager.getSubscription()
  await subscription?.unsubscribe()
  return subscription?.endpoint
}

/** Ends this device's subscription when it was set up by another account. */
export async function discardForeignDevicePush(userId: number) {
  const owner = pushOwner()
  if (owner === null || owner === String(userId)) return
  forgetDevicePush()
  await endDevicePush()
}

export async function installApp() {
  if (!installPrompt.value) return
  const prompt = installPrompt.value
  await prompt.prompt()
  await prompt.userChoice
  installPrompt.value = null
}

import { ref } from 'vue'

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

/** Ends this device's subscription and returns its former endpoint. */
export async function disableDevicePush(): Promise<string | undefined> {
  localStorage.removeItem('pushOwner')
  if (!pwaSupported) return undefined
  const worker = await navigator.serviceWorker.getRegistration('/')
  const subscription = await worker?.pushManager.getSubscription()
  await subscription?.unsubscribe()
  return subscription?.endpoint
}

/** Ends this device's subscription when it was set up by another account. */
export async function discardForeignDevicePush(userId: number) {
  const owner = localStorage.getItem('pushOwner')
  if (owner === null || owner === String(userId)) return
  await disableDevicePush()
}

export async function installApp() {
  if (!installPrompt.value) return
  const prompt = installPrompt.value
  await prompt.prompt()
  await prompt.userChoice
  installPrompt.value = null
}

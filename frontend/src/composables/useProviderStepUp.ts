import { reactive } from 'vue'
import { authApi } from '@/api/auth'
import { oidcApi } from '@/api/oidc'
import { getApiErrorMessage } from '@/utils/apiError'
import { oidcErrorMessage } from '@/utils/oidcErrors'
import { onStepUpResult } from '@/utils/stepUpChannel'

/** After this time the dialog also offers to continue in the same window. */
export const REDIRECT_OFFER_MS = 15_000

export const providerStepUpState = reactive({
  /** A popup is open and the dialog waits for its result. */
  waiting: false,
  /** Offer the full page redirect, because the popup is blocked or takes long. */
  offerRedirect: false,
  error: '',
})

let stopWaiting: (() => void) | null = null

/** Installed iOS apps open a separate browser that does not share the session. */
export function popupUnsupported(): boolean {
  return typeof BroadcastChannel === 'undefined' || (navigator as Navigator & { standalone?: boolean }).standalone === true
}

/** Ends the attempt; a late result of its popup no longer has an effect. */
export function resetProviderStepUp(): void {
  stopWaiting?.()
  stopWaiting = null
  Object.assign(providerStepUpState, { waiting: false, offerRedirect: false, error: '' })
}

function openPopup(): Window | null {
  const width = 480
  const height = 720
  const left = Math.max(0, Math.round(window.screenX + (window.outerWidth - width) / 2))
  const top = Math.max(0, Math.round(window.screenY + (window.outerHeight - height) / 2))
  return window.open('', '_blank', `popup,width=${width},height=${height},left=${left},top=${top}`)
}

async function confirmedAt(): Promise<number> {
  return (await authApi.session()).data.step_up_confirmed_at ?? 0
}

/**
 * Lets the account confirm at the identity provider in a popup. Must run directly
 * in the click handler, otherwise the browser blocks the window. `onConfirmed`
 * runs once, and only after the server reports a newer confirmation than before.
 */
export async function confirmInPopup(onConfirmed: () => void): Promise<void> {
  resetProviderStepUp()
  const popup = openPopup()
  if (!popup) {
    Object.assign(providerStepUpState, { offerRedirect: true, error: 'Der Browser hat das neue Fenster blockiert.' })
    return
  }

  let active = true
  let before: number | null = null
  const fail = (message: string) => {
    resetProviderStepUp()
    Object.assign(providerStepUpState, { offerRedirect: true, error: message })
  }
  const check = async (finished: boolean) => {
    if (!active || before === null) return
    try {
      const confirmed = (await confirmedAt()) > before
      if (!active) return
      if (confirmed) {
        resetProviderStepUp()
        onConfirmed()
      } else if (finished) {
        fail('Der JF-Manager hat keine neue Bestätigung erhalten. Bitte versuche es erneut.')
      }
    } catch (err) {
      if (active && finished) fail(getApiErrorMessage(err, 'Die Bestätigung konnte nicht geprüft werden.'))
    }
  }
  // The message may get lost, so returning to this window checks as well. The
  // popup handle is no help: COOP reports it as closed once it left our origin.
  const onReturn = () => {
    if (document.visibilityState === 'visible') void check(false)
  }
  const stopListening = onStepUpResult(({ error }) => {
    if (error) fail(oidcErrorMessage(error))
    else void check(true)
  })
  const timer = window.setTimeout(() => { providerStepUpState.offerRedirect = true }, REDIRECT_OFFER_MS)
  window.addEventListener('focus', onReturn)
  document.addEventListener('visibilitychange', onReturn)
  stopWaiting = () => {
    active = false
    stopListening()
    window.clearTimeout(timer)
    window.removeEventListener('focus', onReturn)
    document.removeEventListener('visibilitychange', onReturn)
  }
  providerStepUpState.waiting = true

  try {
    before = await confirmedAt()
    const url = (await oidcApi.getLoginUrl(undefined, true, true)).data.authorization_url
    if (active) popup.location.replace(url)
    else popup.close()
  } catch (err) {
    popup.close()
    if (active) fail(getApiErrorMessage(err, 'Der Anmeldedienst ist nicht erreichbar.'))
  }
}

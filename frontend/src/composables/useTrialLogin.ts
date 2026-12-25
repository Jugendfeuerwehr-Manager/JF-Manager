import { onScopeDispose, reactive } from 'vue'
import { oidcApi } from '@/api/oidc'
import type { FactorSettings, TrialReport } from '@/types/oidc'
import { getApiErrorMessage } from '@/utils/apiError'
import { onStepUpResult, TRIAL_CHANNEL } from '@/utils/stepUpChannel'

/**
 * Runs a trial login in a window of its own and hands over the report. The window
 * opens after the server prepared the login (that may ask for a confirmation
 * first), so a strict browser can block it; then `url` holds the address for a
 * link the person clicks.
 */
export function useTrialLogin(onReport: (report: TrialReport) => void) {
  const state = reactive({ busy: false, waiting: false, blocked: false, url: '', error: '' })
  let stopWaiting: (() => void) | null = null

  function cancel() {
    stopWaiting?.()
    stopWaiting = null
    Object.assign(state, { busy: false, waiting: false, blocked: false, url: '' })
  }

  function wait() {
    let active = true
    let asking = false
    let askAgain = false
    // The message is only a hint and may get lost, so returning to this window asks as well.
    const ask = async () => {
      if (!active) return
      if (asking) {
        askAgain = true
        return
      }
      asking = true
      try {
        const { data } = await oidcApi.takeTrialReport()
        if (!active || data.status === 'pending') return
        cancel()
        onReport(data.report)
      } catch (err) {
        if (!active) return
        cancel()
        state.error = getApiErrorMessage(err, 'Das Ergebnis konnte nicht geladen werden.')
      } finally {
        asking = false
        if (askAgain) {
          askAgain = false
          void ask()
        }
      }
    }
    const onReturn = () => {
      if (document.visibilityState === 'visible') void ask()
    }
    const stopListening = onStepUpResult(() => void ask(), TRIAL_CHANNEL)
    window.addEventListener('focus', onReturn)
    document.addEventListener('visibilitychange', onReturn)
    stopWaiting = () => {
      active = false
      stopListening()
      window.removeEventListener('focus', onReturn)
      document.removeEventListener('visibilitychange', onReturn)
    }
    state.waiting = true
  }

  async function start(factor?: FactorSettings) {
    cancel()
    state.error = ''
    state.busy = true
    try {
      const { authorization_url: url } = (await oidcApi.startTrial(factor)).data
      wait()
      state.url = url
      state.blocked = !window.open(url, '_blank', 'popup,width=480,height=720')
    } catch (err) {
      cancel()
      state.error = getApiErrorMessage(err, 'Die Probeanmeldung konnte nicht gestartet werden.')
    } finally {
      state.busy = false
    }
  }

  onScopeDispose(cancel)
  return { state, start, cancel }
}

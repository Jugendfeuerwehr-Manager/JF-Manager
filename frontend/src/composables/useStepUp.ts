import { reactive } from 'vue'
import type { StepUpReason } from '@/api'
import { authApi } from '@/api/auth'
import { confirmInPopup, resetProviderStepUp } from '@/composables/useProviderStepUp'
import { getApiErrorMessage } from '@/utils/apiError'
import { getPasskeyAssertion, passkeyErrorMessage, passkeysSupported } from '@/utils/webauthn'

/** Shared state of the single global step-up confirmation dialog. */
export const stepUpState = reactive({
  visible: false,
  busy: false,
  needsPassword: true,
  needsCode: false,
  /** The account has passkeys and this browser can use them (SEC-11). */
  passkeyAvailable: false,
  /** Passkey-only accounts may fall back to a recovery code. */
  codeOptional: false,
  ssoOnly: false,
  reason: 'action' as StepUpReason,
  /** How long the confirmation counts; configurable by the organisation. */
  validMinutes: 5,
  error: '',
})

let resolveRequest: ((confirmed: boolean) => void) | null = null

/** Opens the dialog; resolves true once the server accepted the confirmation. */
export async function requestStepUp(usesPassword: boolean, reason: StepUpReason = 'action'): Promise<boolean> {
  let needsPassword = usesPassword
  let managedByProvider = false
  let validMinutes = 5
  let needsCode = false
  let passkeyAvailable = false
  let codeOptional = false
  try {
    const status = (await authApi.mfaStatus()).data
    passkeyAvailable = status.passkeys.length > 0 && passkeysSupported()
    // Passkey-only accounts confirm with the key; the code field is a fallback.
    needsCode = status.totp_enabled || (status.enabled && !passkeyAvailable)
    codeOptional = status.enabled && !status.totp_enabled && passkeyAvailable
    needsPassword = status.uses_password ?? usesPassword
    managedByProvider = !!status.managed_by_provider
    validMinutes = Math.round((status.step_up_max_age_seconds ?? 300) / 60)
  } catch {
    // Without status the server still decides; ask for the password only.
  }
  Object.assign(stepUpState, {
    visible: true,
    busy: false,
    needsPassword,
    needsCode,
    passkeyAvailable,
    codeOptional,
    ssoOnly: managedByProvider || (!needsPassword && !needsCode && !passkeyAvailable && !codeOptional),
    reason,
    validMinutes,
    error: '',
  })
  return new Promise<boolean>(resolve => { resolveRequest = resolve })
}

function finish(confirmed: boolean) {
  resetProviderStepUp()
  stepUpState.visible = false
  resolveRequest?.(confirmed)
  resolveRequest = null
}

export async function confirmStepUp(password: string, code: string) {
  stepUpState.busy = true
  stepUpState.error = ''
  try {
    await authApi.reauthenticate({
      password: stepUpState.needsPassword ? password : undefined,
      code: stepUpState.needsCode ? code.trim() : undefined,
    })
    finish(true)
  } catch (err) {
    stepUpState.error = getApiErrorMessage(err, 'Bestätigung fehlgeschlagen.')
  } finally {
    stepUpState.busy = false
  }
}

export async function confirmStepUpWithPasskey(password: string) {
  stepUpState.busy = true
  stepUpState.error = ''
  try {
    const options = (await authApi.reauthPasskeyOptions()).data
    const passkey = await getPasskeyAssertion(options)
    await authApi.reauthenticate({ password: stepUpState.needsPassword ? password : undefined, passkey })
    finish(true)
  } catch (err) {
    stepUpState.error = passkeyErrorMessage(err) ?? getApiErrorMessage(err, 'Bestätigung fehlgeschlagen.')
  } finally {
    stepUpState.busy = false
  }
}

/** Confirms at the identity provider; call it directly from the click handler. */
export function confirmStepUpAtProvider() {
  return confirmInPopup(() => finish(true))
}

export function cancelStepUp() {
  finish(false)
}

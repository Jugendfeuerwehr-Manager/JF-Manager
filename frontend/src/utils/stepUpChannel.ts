/**
 * The provider popup tells the main window that it is finished. The message is
 * only a hint: the main window asks the server whether the confirmation counts.
 * BroadcastChannel works although Cross-Origin-Opener-Policy cuts window.opener.
 */
const CHANNEL = 'jf-oidc-step-up'

export interface StepUpMessage {
  /** Fixed error code of the backend; empty after success. */
  error: string
}

export function announceStepUpResult(error: string): void {
  if (typeof BroadcastChannel === 'undefined') return
  const channel = new BroadcastChannel(CHANNEL)
  channel.postMessage({ error } satisfies StepUpMessage)
  channel.close()
}

/** Returns a function that stops listening. */
export function onStepUpResult(listener: (message: StepUpMessage) => void): () => void {
  if (typeof BroadcastChannel === 'undefined') return () => {}
  const channel = new BroadcastChannel(CHANNEL)
  channel.onmessage = event => {
    const error = (event.data as Partial<StepUpMessage> | null)?.error
    listener({ error: typeof error === 'string' ? error : '' })
  }
  return () => channel.close()
}

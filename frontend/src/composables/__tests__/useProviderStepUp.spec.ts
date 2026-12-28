import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises } from '@vue/test-utils'

const { session, getLoginUrl, mfaStatus } = vi.hoisted(() => ({ session: vi.fn(), getLoginUrl: vi.fn(), mfaStatus: vi.fn() }))
vi.mock('@/api/auth', () => ({ authApi: { session, mfaStatus } }))
vi.mock('@/api/oidc', () => ({ oidcApi: { getLoginUrl } }))

class FakeChannel {
  static open = new Set<FakeChannel>()
  onmessage: ((event: { data: unknown }) => void) | null = null
  constructor() { FakeChannel.open.add(this) }
  close() { FakeChannel.open.delete(this) }
  postMessage(data: unknown) { FakeChannel.open.forEach(item => { if (item !== this) item.onmessage?.({ data }) }) }
}
vi.stubGlobal('BroadcastChannel', FakeChannel)

import { confirmInPopup, providerStepUpState, REDIRECT_OFFER_MS, resetProviderStepUp } from '../useProviderStepUp'
import { cancelStepUp, confirmStepUpAtProvider, requestStepUp, stepUpState } from '../useStepUp'
import { announceStepUpResult } from '@/utils/stepUpChannel'

const stamp = (value: number | null) => session.mockResolvedValue({ data: { authenticated: true, step_up_confirmed_at: value } })
const popup = { location: { replace: vi.fn() }, close: vi.fn() }
const open = vi.spyOn(window, 'open')

describe('confirmation in the provider popup', () => {
  const onConfirmed = vi.fn()
  beforeEach(() => {
    vi.clearAllMocks()
    vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'] })
    open.mockReturnValue(popup as unknown as Window)
    getLoginUrl.mockResolvedValue({ data: { authorization_url: 'https://idp.example/authorize' } })
    stamp(100)
  })
  afterEach(() => { resetProviderStepUp(); vi.useRealTimers() })

  const start = async () => { const run = confirmInPopup(onConfirmed); expect(open).toHaveBeenCalledOnce(); await run }

  it('opens the window within the click and sends it to the provider', async () => {
    await start()
    expect(getLoginUrl).toHaveBeenCalledWith(undefined, true, true)
    expect(popup.location.replace).toHaveBeenCalledWith('https://idp.example/authorize')
    expect(providerStepUpState.waiting).toBe(true)
  })

  it('a message without a newer confirmation on the server confirms nothing', async () => {
    await start()
    announceStepUpResult('')
    await flushPromises()
    expect(onConfirmed).not.toHaveBeenCalled()
    expect(providerStepUpState.error).toContain('keine neue Bestätigung')
  })

  it('confirms exactly once after the server reports it', async () => {
    await start()
    stamp(200)
    announceStepUpResult('')
    window.dispatchEvent(new Event('focus'))
    await flushPromises()
    announceStepUpResult('')
    await flushPromises()
    expect(onConfirmed).toHaveBeenCalledOnce()
    expect(FakeChannel.open.size).toBe(0)
  })

  it('checks when the person returns, even if the message got lost', async () => {
    await start()
    window.dispatchEvent(new Event('focus'))
    await flushPromises()
    expect(providerStepUpState).toMatchObject({ waiting: true, error: '' })
    stamp(200)
    window.dispatchEvent(new Event('focus'))
    await flushPromises()
    expect(onConfirmed).toHaveBeenCalledOnce()
  })

  it('shows the reason of a failed confirmation', async () => {
    await start()
    announceStepUpResult('account_mismatch')
    expect(providerStepUpState).toMatchObject({ waiting: false, offerRedirect: true })
    expect(providerStepUpState.error).toContain('anderes Konto')
  })

  it('offers the redirect if the window is blocked or takes long', async () => {
    open.mockReturnValue(null)
    await start()
    expect(providerStepUpState).toMatchObject({ waiting: false, offerRedirect: true })
    expect(getLoginUrl).not.toHaveBeenCalled()

    open.mockReturnValue(popup as unknown as Window)
    await confirmInPopup(onConfirmed)
    expect(providerStepUpState.offerRedirect).toBe(false)
    vi.advanceTimersByTime(REDIRECT_OFFER_MS)
    expect(providerStepUpState).toMatchObject({ waiting: true, offerRedirect: true })
  })

  it('closes the empty window if the provider is unreachable', async () => {
    getLoginUrl.mockRejectedValue(new Error('offline'))
    await start()
    expect(popup.close).toHaveBeenCalledOnce()
    expect(providerStepUpState.error).not.toBe('')
  })

  it('a cancelled dialog ignores the late result', async () => {
    mfaStatus.mockResolvedValue({ data: { enabled: false, totp_enabled: false, passkeys: [], managed_by_provider: true, uses_password: false } })
    const result = requestStepUp(false)
    await flushPromises()
    expect(stepUpState.ssoOnly).toBe(true)
    await confirmStepUpAtProvider()
    cancelStepUp()
    stamp(200)
    announceStepUpResult('')
    await flushPromises()
    await expect(result).resolves.toBe(false)
    expect(providerStepUpState.waiting).toBe(false)
  })
})

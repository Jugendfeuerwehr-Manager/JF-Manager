import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { effectScope } from 'vue'
import { flushPromises } from '@vue/test-utils'

const { startTrial, takeTrialReport } = vi.hoisted(() => ({ startTrial: vi.fn(), takeTrialReport: vi.fn() }))
vi.mock('@/api/oidc', () => ({ oidcApi: { startTrial, takeTrialReport } }))

class FakeChannel {
  static open = new Set<FakeChannel>()
  onmessage: ((event: { data: unknown }) => void) | null = null
  constructor(readonly name: string) { FakeChannel.open.add(this) }
  close() { FakeChannel.open.delete(this) }
  postMessage(data: unknown) { FakeChannel.open.forEach(item => { if (item !== this && item.name === this.name) item.onmessage?.({ data }) }) }
}
vi.stubGlobal('BroadcastChannel', FakeChannel)

import { useTrialLogin } from '../useTrialLogin'
import { announceStepUpResult, TRIAL_CHANNEL } from '@/utils/stepUpChannel'

const report = { ok: false, error: 'client_rejected' }
const open = vi.spyOn(window, 'open')

describe('trial login', () => {
  const onReport = vi.fn()
  let scope = effectScope()
  const run = () => { scope = effectScope(); return scope.run(() => useTrialLogin(onReport))! }
  beforeEach(() => {
    vi.clearAllMocks()
    open.mockReturnValue({} as Window)
    startTrial.mockResolvedValue({ data: { authorization_url: 'https://idp.example/authorize' } })
    takeTrialReport.mockResolvedValue({ data: { status: 'pending' } })
  })
  afterEach(() => scope.stop())

  it('hands over the report once, although message and focus both ask for it', async () => {
    const trial = run()
    await trial.start()
    window.dispatchEvent(new Event('focus'))
    await flushPromises()
    expect(trial.state.waiting).toBe(true)
    expect(onReport).not.toHaveBeenCalled()
    takeTrialReport.mockResolvedValueOnce({ data: { status: 'done', report } })
    announceStepUpResult('', TRIAL_CHANNEL)
    window.dispatchEvent(new Event('focus'))
    await flushPromises()
    expect(onReport).toHaveBeenCalledExactlyOnceWith(report)
    expect(trial.state.waiting).toBe(false)
  })

  it('does not lose a message that arrives while it is already asking', async () => {
    await run().start()
    let answer: (value: unknown) => void = () => {}
    takeTrialReport.mockReturnValueOnce(new Promise(resolve => { answer = resolve }))
    window.dispatchEvent(new Event('focus'))
    takeTrialReport.mockResolvedValueOnce({ data: { status: 'done', report } })
    announceStepUpResult('', TRIAL_CHANNEL)
    answer({ data: { status: 'pending' } })
    await flushPromises()
    expect(onReport).toHaveBeenCalledOnce()
  })

  it('ignores confirmations of the step-up dialog', async () => {
    await run().start()
    announceStepUpResult('')
    await flushPromises()
    expect(takeTrialReport).not.toHaveBeenCalled()
  })

  it('offers the address if the browser blocks the window, and shows refusals', async () => {
    open.mockReturnValue(null)
    const trial = run()
    await trial.start()
    expect(trial.state).toMatchObject({ waiting: true, blocked: true, url: 'https://idp.example/authorize' })
    startTrial.mockRejectedValue({ response: { status: 400, data: { detail: 'Zuerst die Verbindung speichern.' } } })
    await trial.start()
    expect(trial.state).toMatchObject({ waiting: false, busy: false, error: 'Zuerst die Verbindung speichern.' })
  })

  it('stops listening when the page is left', async () => {
    await run().start()
    scope.stop()
    announceStepUpResult('', TRIAL_CHANNEL)
    await flushPromises()
    expect(takeTrialReport).not.toHaveBeenCalled()
    expect(FakeChannel.open.size).toBe(0)
  })
})

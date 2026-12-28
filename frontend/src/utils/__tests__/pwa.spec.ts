import { describe, it, expect, beforeEach, vi } from 'vitest'
import { discardForeignDevicePush, showAppBadge } from '../pwa'

const unsubscribe = vi.fn().mockResolvedValue(true)

describe('discardForeignDevicePush (#51)', () => {
  beforeEach(() => {
    localStorage.clear()
    unsubscribe.mockClear()
    Object.defineProperty(navigator, 'serviceWorker', {
      configurable: true,
      value: {
        getRegistration: vi.fn().mockResolvedValue({
          pushManager: { getSubscription: vi.fn().mockResolvedValue({ unsubscribe }) },
        }),
      },
    })
  })

  it('keeps the subscription of the signed-in account', async () => {
    localStorage.setItem('pushOwner', '7')

    await discardForeignDevicePush(7)

    expect(localStorage.getItem('pushOwner')).toBe('7')
    expect(unsubscribe).not.toHaveBeenCalled()
  })

  it('leaves the device alone when nobody subscribed', async () => {
    await discardForeignDevicePush(7)

    expect(unsubscribe).not.toHaveBeenCalled()
  })

  it('drops the owner of another account', async () => {
    localStorage.setItem('pushOwner', '3')

    await discardForeignDevicePush(7)

    expect(localStorage.getItem('pushOwner')).toBeNull()
  })
})

describe('showAppBadge', () => {
  it('sets the number and ignores browsers without the API', () => {
    expect(() => showAppBadge(3)).not.toThrow()
    const setAppBadge = vi.fn().mockRejectedValue(new Error('not installed'))
    Object.defineProperty(navigator, 'setAppBadge', { configurable: true, value: setAppBadge })
    showAppBadge(3)
    expect(setAppBadge).toHaveBeenCalledWith(3)
  })
})

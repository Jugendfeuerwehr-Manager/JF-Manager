import { afterEach, beforeAll, beforeEach, describe, expect, it, vi } from 'vitest'
import { closeOnBack, installBackToClose } from '../backToClose'

const routerListener = vi.fn()
const go = vi.fn()

function pop(position: number) {
  vi.spyOn(window.history, 'state', 'get').mockReturnValue({ position })
  window.dispatchEvent(new PopStateEvent('popstate'))
}

describe('back closes the open window first', () => {
  beforeAll(() => {
    installBackToClose()
    window.addEventListener('popstate', routerListener)
  })
  beforeEach(() => {
    vi.spyOn(window.history, 'go').mockImplementation(go)
    vi.spyOn(window.history, 'state', 'get').mockReturnValue({ position: 4 })
  })
  afterEach(() => { vi.restoreAllMocks(); routerListener.mockReset(); go.mockReset() })

  it('closes only the topmost window, stays on the page and hides both moves from the router', () => {
    const lower = vi.fn()
    const upper = vi.fn()
    const releaseLower = closeOnBack(lower)
    const releaseUpper = closeOnBack(upper)

    pop(3)
    expect(upper).toHaveBeenCalledOnce()
    expect(lower).not.toHaveBeenCalled()
    expect(go).toHaveBeenCalledWith(1)
    pop(4)
    expect(routerListener).not.toHaveBeenCalled()

    releaseUpper()
    pop(3)
    expect(lower).toHaveBeenCalledOnce()
    pop(4)
    releaseLower()
  })

  it('leaves "back" to the router when nothing is open', () => {
    closeOnBack(vi.fn())()
    pop(3)
    expect(routerListener).toHaveBeenCalledOnce()
    expect(go).not.toHaveBeenCalled()
  })
})

import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createRouter, createWebHistory, type Router } from 'vue-router'
import { MAX_AGE_MS } from '@/utils/responseCache'
import { installReturnPlace } from '../returnPlace'
import { scrollBehavior } from '../scroll'

const page = { template: '<p />' }

function scrollTo(top: number) {
  Object.defineProperty(window, 'scrollY', { configurable: true, value: top })
}

describe('back links of the app', () => {
  let router: Router

  beforeEach(async () => {
    localStorage.setItem('activeDepartmentId', '1')
    window.history.replaceState(null, '', '/')
    Object.defineProperty(document.documentElement, 'scrollHeight', { configurable: true, value: 5000 })
    router = createRouter({
      history: createWebHistory(),
      routes: ['/', '/members', '/members/:id', '/members/:id/edit', '/orders'].map((path) => ({ path, component: page })),
    })
    installReturnPlace(router)
    await router.push('/orders')
    await router.push('/members?offset=20&status=1')
    scrollTo(640)
  })
  afterEach(() => {
    vi.useRealTimers()
    scrollTo(0)
    localStorage.clear()
  })

  const address = () => router.currentRoute.value.fullPath
  const scroll = (from: string) => scrollBehavior(router.currentRoute.value, router.resolve(from) as never, null)

  it('lead to the same page of the list and the same place', async () => {
    await router.push('/members/5')
    scrollTo(0)
    await router.push('/members')
    expect(address()).toBe('/members?offset=20&status=1')
    expect(await scroll('/members/5')).toEqual({ left: 0, top: 640 })
  })

  it('still do after editing', async () => {
    await router.push('/members/5')
    await router.push('/members/5/edit')
    scrollTo(0)
    await router.push('/members/5')
    await router.push('/members')
    expect(address()).toBe('/members?offset=20&status=1')
    expect(await scroll('/members/5')).toEqual({ left: 0, top: 640 })
  })

  it('leave links with their own filters and other modules alone', async () => {
    await router.push('/members/5')
    await router.push('/members?status=2')
    expect(address()).toBe('/members?status=2')
    expect(await scroll('/members/5')).toEqual({ left: 0, top: 0 })
    await router.push('/orders')
    await router.push('/members')
    expect(address()).toBe('/members')
    expect(await scroll('/orders')).toEqual({ left: 0, top: 0 })
  })

  it('forget the place in another department and after a while', async () => {
    await router.push('/members/5')
    localStorage.setItem('activeDepartmentId', '2')
    await router.push('/members')
    expect(address()).toBe('/members')

    vi.useFakeTimers({ toFake: ['Date'] })
    await router.push('/members?offset=40')
    await router.push('/members/5')
    vi.setSystemTime(Date.now() + MAX_AGE_MS + 1)
    await router.push('/members')
    expect(address()).toBe('/members')
  })

  it('do not pull the page away from someone who scrolls already', async () => {
    Object.defineProperty(document.documentElement, 'scrollHeight', { configurable: true, value: 100 })
    await router.push('/members/5')
    await router.push('/members')
    const result = scroll('/members/5')
    await new Promise((resolve) => setTimeout(resolve, 30))
    window.dispatchEvent(new Event('touchstart'))
    expect(await result).toBe(false)
  })
})

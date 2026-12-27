import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter, type RouteLocationNormalizedLoaded, type Router } from 'vue-router'
import { hardNavigate } from '@/utils/navigation'
import { directionOf, installPageTransitions } from '../pageTransitions'
import { installNavigationProgress, navigationPending } from '../navigationProgress'
import { preloadRoute, reloadOnMissingChunk } from '../preload'
import { isSamePage } from '../samePage'
import { scrollBehavior } from '../scroll'

vi.mock('@/utils/navigation', () => ({ hardNavigate: vi.fn() }))
const page = { template: '<p />' }

function routes(extra: Record<string, () => Promise<unknown>> = {}): Router {
  return createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/', name: 'home', component: page },
      { path: '/members', name: 'members', component: page },
      { path: '/members/:id', name: 'member', component: page },
      { path: '/settings/people/:personId?', name: 'people', component: page },
      ...Object.entries(extra).map(([path, component]) => ({ path, component })),
    ],
  })
}

describe('what counts as another page', () => {
  const router = routes()
  const at = (path: string) => router.resolve(path) as RouteLocationNormalizedLoaded

  it('leaves filters, tabs and list details alone', () => {
    expect(isSamePage(at('/members?search=a'), at('/members'))).toBe(true)
    expect(isSamePage(at('/settings/people/3'), at('/settings/people'))).toBe(true)
    expect(isSamePage(at('/members/2'), at('/members/1'))).toBe(false)
    expect(isSamePage(at('/members/2'), at('/members'))).toBe(false)
  })

  it('knows the direction', () => {
    expect(directionOf(at('/members/2'), at('/members'), false)).toBe('forward')
    expect(directionOf(at('/members'), at('/members/2'), false)).toBe('back')
    expect(directionOf(at('/members/2'), at('/members'), true)).toBe('back')
    expect(directionOf(at('/members'), at('/'), false)).toBe('switch')
  })

  it('starts new pages at the top, returns to the earlier position and keeps it for filters', async () => {
    const scroll = (to: string, from: string, saved: { left: number; top: number } | null) =>
      scrollBehavior(at(to), at(from), saved)
    expect(await scroll('/members/2', '/members', null)).toEqual({ top: 0, left: 0 })
    expect(await scroll('/members?search=a', '/members', null)).toBe(false)
    expect(await scroll('/members', '/members/2', { left: 0, top: 0 })).toEqual({ left: 0, top: 0 })
  })
})

describe('page transitions', () => {
  const start = vi.fn((update: () => Promise<void>) => {
    const done = update()
    return { ready: done, updateCallbackDone: done, finished: done }
  })
  const reducedMotion = vi.fn(() => false)

  beforeEach(() => {
    start.mockClear()
    Object.defineProperty(document, 'startViewTransition', { configurable: true, value: start })
    vi.stubGlobal('matchMedia', () => ({ matches: reducedMotion() }))
  })
  afterEach(() => {
    Reflect.deleteProperty(document, 'startViewTransition')
    vi.unstubAllGlobals()
  })

  it('blends pages, but neither the first page nor filters', async () => {
    const router = routes()
    installPageTransitions(router)
    await router.push('/members')
    await router.push('/members?search=a')
    expect(start).not.toHaveBeenCalled()
    await router.push('/members/1')
    expect(start).toHaveBeenCalledOnce()
    expect(document.documentElement.dataset.pageDirection).toBe('forward')
    // The browser waits for this promise; it must always end.
    await start.mock.results[0]!.value.finished
  })

  it('stays out of the way for people who asked for less motion', async () => {
    reducedMotion.mockReturnValue(true)
    const router = routes()
    installPageTransitions(router)
    await router.push('/')
    await router.push('/members')
    expect(start).not.toHaveBeenCalled()
    expect(router.currentRoute.value.path).toBe('/members')
    reducedMotion.mockReturnValue(false)
  })
})

describe('loading program files', () => {
  it('fetches the files of a page before it is opened', async () => {
    const load = vi.fn(async () => page)
    const router = routes({ '/training': load })
    await preloadRoute(router, '/training')
    expect(load).toHaveBeenCalledOnce()
    expect(router.currentRoute.value.path).toBe('/')
  })

  it('shows the progress only for slow page changes', async () => {
    vi.useFakeTimers()
    let ready = (_: unknown) => {}
    const router = routes({ '/training': () => new Promise((resolve) => { ready = resolve }) })
    installNavigationProgress(router)
    await router.push('/')
    const opened = router.push('/training')
    await vi.advanceTimersByTimeAsync(100)
    expect(navigationPending.value).toBe(false)
    await vi.advanceTimersByTimeAsync(100)
    expect(navigationPending.value).toBe(true)
    ready(page)
    await opened
    expect(navigationPending.value).toBe(false)
    vi.useRealTimers()
  })

  it('loads the page anew once when its file is gone after an update', async () => {
    const router = routes({
      '/training': () => Promise.reject(new TypeError('Failed to fetch dynamically imported module: /assets/x.js')),
      '/broken': () => Promise.reject(new Error('Programmfehler')),
    })
    reloadOnMissingChunk(router)
    await router.push('/')
    await router.push('/broken').catch(() => undefined)
    expect(hardNavigate).not.toHaveBeenCalled()
    await router.push('/training').catch(() => undefined)
    await router.push('/training').catch(() => undefined)
    expect(hardNavigate).toHaveBeenCalledExactlyOnceWith('/training')
  })
})

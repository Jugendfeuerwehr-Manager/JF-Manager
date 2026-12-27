import { nextTick } from 'vue'
import type { Router, RouteLocationNormalized } from 'vue-router'
import { isSamePage } from '@/router/samePage'

/**
 * Short transition between pages with the View Transitions API (styles: assets/transitions.css).
 *
 * The browser blends pictures of the old and new page, so the new page is never held back.
 * Browsers without the API, and people who asked for less motion, simply see the new page.
 */
export type PageDirection = 'forward' | 'back' | 'switch'

/** Deeper into a module slides forward, back out slides back, another module only fades. */
export function directionOf(to: RouteLocationNormalized, from: RouteLocationNormalized, wentBack: boolean): PageDirection {
  if (wentBack) return 'back'
  if (from.path !== '/' && to.path.startsWith(`${from.path}/`)) return 'forward'
  if (to.path !== '/' && from.path.startsWith(`${to.path}/`)) return 'back'
  return 'switch'
}

const historyPosition = () => Number((window.history.state as { position?: number } | null)?.position ?? 0)

export function installPageTransitions(router: Router) {
  let finish: (() => void) | null = null
  let position = historyPosition()
  /** Safari animates its own swipe gesture; a second animation on top would flicker. */
  let animatedByBrowser = false

  function end() {
    finish?.()
    finish = null
  }

  window.addEventListener('popstate', (event) => {
    animatedByBrowser = (event as PopStateEvent & { hasUAVisualTransition?: boolean }).hasUAVisualTransition === true
  }, { capture: true })

  router.beforeResolve((to, from) => {
    end()
    const skip = animatedByBrowser
    animatedByBrowser = false
    // `from` has no match on the very first page.
    if (skip || !from.matched.length || isSamePage(to, from)) return
    if (typeof document.startViewTransition !== 'function' || document.visibilityState !== 'visible') return
    if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) return

    document.documentElement.dataset.pageDirection = directionOf(to, from, historyPosition() < position)
    return new Promise<void>((resolve) => {
      const transition = document.startViewTransition(() => new Promise<void>((done) => {
        finish = done
        resolve()
      }))
      // A quick second click skips the running transition; that is no error.
      transition.ready.catch(() => undefined)
      transition.updateCallbackDone.catch(() => undefined)
      transition.finished.catch(() => undefined)
    })
  })

  router.afterEach(async () => {
    position = historyPosition()
    await nextTick()
    end()
  })
  router.onError(end)
}

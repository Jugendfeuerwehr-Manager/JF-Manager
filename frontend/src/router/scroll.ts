import { nextTick } from 'vue'
import type { RouterScrollBehavior } from 'vue-router'
import { placeTop } from '@/router/returnPlace'
import { isSamePage } from '@/router/samePage'

/** How long "back" waits for the content that reaches down to the earlier position. */
const WAIT_MS = 3000
const OWN_MOVES = ['wheel', 'touchstart', 'pointerdown', 'keydown'] as const

let latest = 0

/** False if the person moved on meanwhile; the page must not jump under their finger. */
function reachable(top: number): Promise<boolean> {
  const call = ++latest
  const until = performance.now() + WAIT_MS
  let moved = false
  const stop = () => { moved = true }
  OWN_MOVES.forEach((name) => window.addEventListener(name, stop, { passive: true, capture: true }))
  return new Promise<boolean>((resolve) => {
    const check = () => {
      if (moved || call !== latest) return resolve(false)
      const longEnough = document.documentElement.scrollHeight - window.innerHeight >= top
      if (longEnough || performance.now() > until) return resolve(true)
      requestAnimationFrame(check)
    }
    check()
  }).finally(() => OWN_MOVES.forEach((name) => window.removeEventListener(name, stop, { capture: true })))
}

/** New pages start at the top, "back" (browser or app) returns to where the person was. */
export const scrollBehavior: RouterScrollBehavior = async (to, from, savedPosition) => {
  if (!savedPosition && isSamePage(to, from)) return false
  const top = savedPosition?.top ?? placeTop(to, from)
  if (top !== null) {
    await nextTick()
    return (await reachable(top)) ? { left: savedPosition?.left ?? 0, top } : false
  }
  latest++
  if (to.hash) return { el: to.hash }
  return { top: 0, left: 0 }
}

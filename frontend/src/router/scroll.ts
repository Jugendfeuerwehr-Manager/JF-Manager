import { nextTick } from 'vue'
import type { RouterScrollBehavior } from 'vue-router'
import { isSamePage } from '@/router/samePage'

/** How long "back" waits for the content that reaches down to the earlier position. */
const WAIT_MS = 600

function reachable(top: number): Promise<void> {
  const until = performance.now() + WAIT_MS
  return new Promise((resolve) => {
    const check = () => {
      const longEnough = document.documentElement.scrollHeight - window.innerHeight >= top
      if (longEnough || performance.now() > until) resolve()
      else requestAnimationFrame(check)
    }
    check()
  })
}

/** New pages start at the top, "back" returns to where the person was. */
export const scrollBehavior: RouterScrollBehavior = async (to, from, savedPosition) => {
  if (savedPosition) {
    await nextTick()
    await reachable(savedPosition.top)
    return savedPosition
  }
  if (isSamePage(to, from)) return false
  if (to.hash) return { el: to.hash }
  return { top: 0, left: 0 }
}

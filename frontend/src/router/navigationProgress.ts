import { readonly, ref } from 'vue'
import type { Router } from 'vue-router'

/** Quick page changes show nothing; a bar that only flashes would be noise. */
const DELAY_MS = 150

const active = ref(false)
/** True while a page change takes noticeably long (slow network). */
export const navigationPending = readonly(active)

export function installNavigationProgress(router: Router) {
  let timer: ReturnType<typeof setTimeout> | undefined

  function stop() {
    clearTimeout(timer)
    active.value = false
  }

  router.beforeEach((to, from) => {
    clearTimeout(timer)
    // On the first page nothing is mounted yet that could show the bar.
    if (from.matched.length && to.path !== from.path) timer = setTimeout(() => { active.value = true }, DELAY_MS)
  })
  router.afterEach(stop)
  router.onError(stop)
}

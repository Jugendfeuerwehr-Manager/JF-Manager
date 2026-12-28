import type { RouteLocationNormalized, RouteLocationRaw, Router } from 'vue-router'
import { directionOf } from '@/router/pageTransitions'
import { isSamePage } from '@/router/samePage'
import { MAX_AGE_MS } from '@/utils/responseCache'

/**
 * Where a page was left: its full address (filters, page of the list) and the scroll position.
 *
 * The browser only knows this for its own back button. The back links of the app, and pages that
 * close after saving, open the parent page anew; this makes them lead to the same place, too.
 * Kept in memory and as long as the answers of the lists (utils/responseCache).
 */
interface Place { fullPath: string; top: number; department: string | null; at: number }

const places = new Map<string, Place>()

// A page number or a position means nothing in the list of another department.
const department = () => localStorage.getItem('activeDepartmentId')

export function rememberPlace(page: RouteLocationNormalized, top: number) {
  places.set(page.path, { fullPath: page.fullPath, top, department: department(), at: Date.now() })
}

function placeOf(to: RouteLocationNormalized, from: RouteLocationNormalized): Place | null {
  if (isSamePage(to, from) || directionOf(to, from, false) !== 'back') return null
  const place = places.get(to.path)
  if (!place || place.department !== department() || Date.now() - place.at > MAX_AGE_MS) return null
  return place
}

/** The earlier position, if exactly this address was left. */
export function placeTop(to: RouteLocationNormalized, from: RouteLocationNormalized): number | null {
  const place = placeOf(to, from)
  return place?.fullPath === to.fullPath ? place.top : null
}

/** The address with the earlier filters, if the link names the bare page only. */
export function earlierAddress(to: RouteLocationNormalized, from: RouteLocationNormalized): RouteLocationRaw | null {
  if (Object.keys(to.query).length || to.hash) return null
  const place = placeOf(to, from)
  return place && place.fullPath !== to.fullPath ? place.fullPath : null
}

const historyPosition = () => (window.history.state as { position?: number } | null)?.position

export function installReturnPlace(router: Router) {
  let position = historyPosition()

  router.beforeEach((to, from) => {
    // The buttons of the browser name the exact address themselves.
    if (historyPosition() !== position) return
    return earlierAddress(to, from) ?? undefined
  })

  router.afterEach((to, from, failure) => {
    position = historyPosition()
    // The old page is still on screen here, so its position is the one the person saw last.
    if (!failure && from.matched.length && !isSamePage(to, from)) rememberPlace(from, window.scrollY)
  })
}

import type { RouteLocationRaw, Router } from 'vue-router'
import { hardNavigate } from '@/utils/navigation'
import { whenIdle } from '@/utils/idle'

/** Pages reached from lists and buttons, by the module they belong to. */
const FOLLOW_UPS: Record<string, string[]> = {
  '/members': ['member-detail', 'member-edit'],
  '/servicebook': ['service-attendance'],
  '/training': ['training-planner', 'training-participation'],
  '/lists': ['list-detail'],
}

type LazyComponent = () => Promise<unknown>

/** Loads the program files of a page; the browser keeps them, so opening it needs no request. */
export function preloadRoute(router: Router, target: RouteLocationRaw): Promise<unknown> {
  const lazy = router.resolve(target).matched
    .flatMap(record => Object.values(record.components ?? {}))
    // Already loaded components are objects.
    .filter((component): component is LazyComponent => typeof component === 'function')
  return Promise.all(lazy.map(load => load())).catch(() => undefined)
}

function savesData(): boolean {
  const connection = (navigator as { connection?: { saveData?: boolean; effectiveType?: string } }).connection
  return !!connection && (connection.saveData === true || /2g/.test(connection.effectiveType ?? ''))
}

/** Leaves the network to the page that is just opening. */
const PRELOAD_DELAY_MS = 1500

/** One page after the other while the browser is idle, so nothing visible waits for it. */
export function preloadModules(router: Router, paths: string[]) {
  if (savesData()) return
  const queue: RouteLocationRaw[] = [
    ...paths,
    ...paths.flatMap(path => FOLLOW_UPS[path] ?? []).map(name => ({ name, params: { id: '0' } })),
  ]
  const next = () => {
    const target = queue.shift()
    if (target) void preloadRoute(router, target).then(() => whenIdle(next))
  }
  window.setTimeout(next, PRELOAD_DELAY_MS)
}

/**
 * After an update the server no longer has the files of the version that is still open; page
 * changes would then do nothing. Load the wanted page anew instead, once per address.
 */
export function reloadOnMissingChunk(router: Router) {
  let attempted: string | null = null
  router.onError((error: unknown, to) => {
    if (!/dynamically imported module|Importing a module script failed|Unable to preload CSS/i.test(String(error))) return
    if (attempted === to.fullPath || !navigator.onLine) return
    attempted = to.fullPath
    hardNavigate(to.fullPath)
  })
}

import type { RouteLocationNormalized } from 'vue-router'

/**
 * Filters, tabs and the open entry of a list with details change the address, not the page.
 * Follows the key of the page in AppLayout: another `id` is another page.
 */
export function isSamePage(to: RouteLocationNormalized, from: RouteLocationNormalized): boolean {
  if (to.path === from.path) return true
  return to.name !== undefined && to.name === from.name && to.params.id === from.params.id && to.params.section === from.params.section
}

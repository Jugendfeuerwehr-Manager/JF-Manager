/**
 * On a phone "back" closes the topmost full-screen form or sheet instead of leaving the page below it.
 *
 * The browser has already moved when it reports "back". The listener returns to the entry the overlay
 * was opened on and hides both moves from the router, so no route guard asks about unsaved changes.
 */
interface Overlay { close: () => void, position: number }

const overlays: Overlay[] = []
let returning = false

const historyPosition = () => Number((window.history.state as { position?: number } | null)?.position ?? 0)

function onPopState(event: PopStateEvent) {
  if (returning) {
    returning = false
    event.stopImmediatePropagation()
    return
  }
  const top = overlays[overlays.length - 1]
  if (!top) return
  const distance = top.position - historyPosition()
  if (distance === 0) return
  event.stopImmediatePropagation()
  returning = true
  window.history.go(distance)
  top.close()
}

/** Must run before the router is created: the router's own listener has to come later. */
export function installBackToClose() {
  window.addEventListener('popstate', onPopState, { capture: true })
}

/** Registers an open overlay. Call the returned function once it is closed. */
export function closeOnBack(close: () => void): () => void {
  const overlay: Overlay = { close, position: historyPosition() }
  overlays.push(overlay)
  return () => {
    const index = overlays.indexOf(overlay)
    if (index !== -1) overlays.splice(index, 1)
  }
}

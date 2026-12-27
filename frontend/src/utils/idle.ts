/** Runs `task` when the browser has nothing better to do (Safari has no requestIdleCallback). */
export function whenIdle(task: () => void, timeout = 3000) {
  if (typeof window.requestIdleCallback === 'function') window.requestIdleCallback(task, { timeout })
  else window.setTimeout(task, 300)
}

/** Resolves once the present state is on screen; work that blocks the browser can follow then. */
export function afterPaint(): Promise<void> {
  return new Promise((resolve) => requestAnimationFrame(() => setTimeout(resolve)))
}

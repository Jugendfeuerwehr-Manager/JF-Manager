/** Runs `task` when the browser has nothing better to do (Safari has no requestIdleCallback). */
export function whenIdle(task: () => void, timeout = 3000) {
  if (typeof window.requestIdleCallback === 'function') window.requestIdleCallback(task, { timeout })
  else window.setTimeout(task, 300)
}

/** People who save data, and very slow connections, only load what they open. */
export function savesData(): boolean {
  const connection = (navigator as { connection?: { saveData?: boolean; effectiveType?: string } }).connection
  return !!connection && (connection.saveData === true || /2g/.test(connection.effectiveType ?? ''))
}

/** Resolves once the present state is on screen; work that blocks the browser can follow then. */
export function afterPaint(): Promise<void> {
  return new Promise((resolve) => requestAnimationFrame(() => setTimeout(resolve)))
}

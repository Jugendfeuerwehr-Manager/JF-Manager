import { nextTick, onUnmounted, ref } from 'vue'

/**
 * Reorder a vertical list by dragging a handle, with mouse, pen or finger.
 *
 * HTML drag and drop does not work on touch screens, so this follows pointer events. The list
 * changes while dragging; `move` gets the current and the new position. Handles need
 * `touch-action: none`, otherwise the browser scrolls instead.
 */
export function usePointerReorder(rows: () => HTMLElement[], move: (from: number, to: number) => void) {
  const dragging = ref<number | null>(null)

  function onPointerMove(event: PointerEvent) {
    const from = dragging.value
    if (from === null) return
    event.preventDefault()
    const boxes = rows().map((row) => row.getBoundingClientRect())
    // Past the middle of a neighbour counts, so rows do not flicker back and forth.
    let to = from
    while (to < boxes.length - 1 && event.clientY > middle(boxes[to + 1]!)) to += 1
    while (to > 0 && event.clientY < middle(boxes[to - 1]!)) to -= 1
    if (to === from) return
    move(from, to)
    dragging.value = to
    // Long lists: keep the dragged row in sight so the list scrolls along.
    void nextTick(() => rows()[to]?.scrollIntoView?.({ block: 'nearest' }))
  }

  function middle(box: DOMRect) {
    return box.top + box.height / 2
  }

  function stop() {
    dragging.value = null
    window.removeEventListener('pointermove', onPointerMove)
    window.removeEventListener('pointerup', stop)
    window.removeEventListener('pointercancel', stop)
  }

  function start(event: PointerEvent, index: number) {
    if (event.button !== 0) return
    dragging.value = index
    window.addEventListener('pointermove', onPointerMove, { passive: false })
    window.addEventListener('pointerup', stop)
    window.addEventListener('pointercancel', stop)
  }

  onUnmounted(stop)
  return { dragging, start }
}

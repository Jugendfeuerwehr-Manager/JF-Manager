import { onBeforeUnmount, onMounted, ref } from 'vue'

const OPEN_MS = 140
const SWITCH_MS = 60
/** While the pointer heads for the open menu it may cross other entries. */
const SWITCH_TOWARDS_MENU_MS = 320
const CLOSE_MS = 300

/**
 * Menu next to a vertical bar that opens when the mouse rests on an entry. Only for the mouse:
 * a tap or the keyboard follows the entry itself, so nothing is reachable by hovering alone.
 */
export function useHoverFlyout() {
  const open = ref('')
  let timer: number | undefined
  let last: { x: number; y: number } | null = null
  let towardsMenu = false
  let covered = false

  function stop() { window.clearTimeout(timer) }

  function show(id: string) {
    stop()
    open.value = id
  }

  function later(ms: number, id: string) {
    stop()
    timer = window.setTimeout(() => { open.value = id }, ms)
  }

  function track(event: PointerEvent) {
    if (last) {
      const right = event.clientX - last.x
      const vertical = Math.abs(event.clientY - last.y)
      if (right || vertical) towardsMenu = right > 0 && right > vertical * 0.4
    }
    last = { x: event.clientX, y: event.clientY }
  }

  /** `id` is empty for entries without a menu. */
  function enter(event: PointerEvent, id: string) {
    if (event.pointerType !== 'mouse') return
    if (!open.value) return later(OPEN_MS, id)
    later(towardsMenu ? SWITCH_TOWARDS_MENU_MS : SWITCH_MS, id)
  }

  function leave(event: PointerEvent) {
    last = null
    if (event.pointerType !== 'mouse') return
    // During a page transition only the root element receives the pointer, although the mouse has
    // not moved. How long that takes depends on the new page, so wait for the next real element.
    covered = event.relatedTarget === document.documentElement
    if (covered) return stop()
    later(CLOSE_MS, '')
  }

  /** Runs before `enter` and `stay`, which keep the menu open if the mouse is still there. */
  function uncover(event: PointerEvent) {
    if (!covered || event.target === document.documentElement) return
    covered = false
    later(CLOSE_MS, '')
  }

  const close = () => show('')
  function onKey(event: KeyboardEvent) { if (event.key === 'Escape') close() }

  onMounted(() => {
    window.addEventListener('keydown', onKey)
    document.addEventListener('pointerover', uncover, { capture: true })
  })
  onBeforeUnmount(() => {
    stop()
    window.removeEventListener('keydown', onKey)
    document.removeEventListener('pointerover', uncover, { capture: true })
  })

  return { open, show, close, stay: stop, track, enter, leave }
}

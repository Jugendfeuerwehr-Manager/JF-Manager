/**
 * The phone's keyboard covers the page without making it smaller: a window at the bottom edge
 * would disappear behind it. While somebody types in a window, `<html>` carries `keyboard-open`
 * and the part of the screen that is still visible; styles.css fits every window into it.
 */
const WINDOWS = '.p-dialog-mask, .p-drawer-mask, .sheet-backdrop, .members-search-overlay'
/** The browser's own bars come and go as well, but are much smaller than a keyboard. */
const SMALLEST_KEYBOARD = 120

export function watchKeyboard(): () => void {
  const visible = window.visualViewport
  if (!visible) return () => {}
  const root = document.documentElement

  function close() {
    root.classList.remove('keyboard-open')
    root.style.removeProperty('--jf-visible-top')
    root.style.removeProperty('--jf-visible-height')
  }

  function update() {
    const covered = root.clientHeight - visible!.height * visible!.scale
    if (covered < SMALLEST_KEYBOARD) return close()

    // Tapping a button takes the focus from the field before the click arrives. The window must not
    // move under the finger, so it stays where it is until the keyboard itself is gone.
    const wasOpen = root.classList.contains('keyboard-open')
    const field = document.activeElement
    if (!wasOpen && !field?.closest(WINDOWS)) return

    root.style.setProperty('--jf-visible-top', `${visible!.offsetTop}px`)
    root.style.setProperty('--jf-visible-height', `${visible!.height}px`)
    if (wasOpen) return
    root.classList.add('keyboard-open')
    requestAnimationFrame(() => field?.scrollIntoView({ block: 'nearest' }))
  }

  visible.addEventListener('resize', update)
  visible.addEventListener('scroll', update)
  document.addEventListener('focusin', update)
  return () => {
    visible.removeEventListener('resize', update)
    visible.removeEventListener('scroll', update)
    document.removeEventListener('focusin', update)
    close()
  }
}

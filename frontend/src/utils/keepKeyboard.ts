/**
 * iOS opens the keyboard only if a field gets the focus during the tap itself.
 * The search window renders later, so a hidden field holds the focus until then.
 */
export function holdKeyboard(): void {
  const field = document.createElement('input')
  field.setAttribute('aria-hidden', 'true')
  field.tabIndex = -1
  // 16px: smaller text would make iOS zoom in.
  field.style.cssText = 'position:fixed;top:0;opacity:0;pointer-events:none;font-size:16px'
  document.body.append(field)
  field.focus({ preventScroll: true })
  setTimeout(() => field.remove(), 1000)
}

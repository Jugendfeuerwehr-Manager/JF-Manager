import { onBeforeUnmount, onMounted } from 'vue'

/**
 * Hand scanner at a PC: it "types" a code within a few milliseconds per character
 * and ends with Enter or Tab. Such bursts are recognised outside of input fields.
 * Normal typing, shortcuts and everything inside form fields stay untouched.
 */
export const SCAN_MAX_GAP_MS = 60
export const SCAN_MIN_LENGTH = 4

const NO_TEXT_INPUTS = ['checkbox', 'radio', 'button', 'submit', 'reset', 'range', 'color', 'file']

export function isEditable(target: EventTarget | null): boolean {
  if (!(target instanceof HTMLElement)) return false
  if (target.isContentEditable || target.tagName === 'TEXTAREA' || target.tagName === 'SELECT') return true
  if (target instanceof HTMLInputElement) return !NO_TEXT_INPUTS.includes(target.type)
  return Boolean(target.closest('[role="combobox"], [role="textbox"], [role="listbox"]'))
}

type ScanKey = Pick<KeyboardEvent, 'key' | 'ctrlKey' | 'altKey' | 'metaKey' | 'target'>

/** Returns the code once a burst of keys looked like a scan. */
export function createScanDetector() {
  let buffer = ''
  let last = 0

  function key(event: ScanKey, now: number): string | null {
    if (event.ctrlKey || event.altKey || event.metaKey || isEditable(event.target)) {
      buffer = ''
      return null
    }
    const inTime = now - last <= SCAN_MAX_GAP_MS
    last = now
    if (!inTime) buffer = ''
    if (event.key === 'Enter' || event.key === 'Tab') {
      const code = buffer
      buffer = ''
      return code.length >= SCAN_MIN_LENGTH ? code : null
    }
    // Shift and similar keys belong to the burst but not to the code.
    if (event.key.length !== 1) return null
    buffer += event.key
    return null
  }

  return { key }
}

export function useScannerKeys(onScan: (code: string) => void, enabled: () => boolean) {
  const detector = createScanDetector()

  function handle(event: KeyboardEvent) {
    const code = detector.key(event, performance.now())
    if (!code || !enabled()) return
    // Enter must not press the button that happens to have the focus.
    event.preventDefault()
    event.stopPropagation()
    onScan(code)
  }

  onMounted(() => window.addEventListener('keydown', handle, true))
  onBeforeUnmount(() => window.removeEventListener('keydown', handle, true))
}

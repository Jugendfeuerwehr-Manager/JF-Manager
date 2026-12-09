import { onBeforeUnmount, onMounted } from 'vue'

/**
 * Handscanner am PC: Ein Scanner „tippt“ den Code in wenigen Millisekunden je Zeichen und schließt mit Enter (oder
 * Tab). Solche Tastenfolgen werden außerhalb von Eingabefeldern erkannt und an ``onScan`` gegeben. Normales Tippen
 * (deutlich langsamer), Tastenkürzel und alles in Formularfeldern bleiben unberührt.
 */
export const SCAN_MAX_GAP_MS = 60
export const SCAN_MIN_LENGTH = 4

export function isEditable(target: EventTarget | null): boolean {
  if (!(target instanceof HTMLElement)) return false
  if (target.isContentEditable) return true
  const tag = target.tagName
  if (tag === 'TEXTAREA' || tag === 'SELECT') return true
  if (tag === 'INPUT') {
    const type = (target as HTMLInputElement).type
    return !['checkbox', 'radio', 'button', 'submit', 'reset', 'range', 'color', 'file'].includes(type)
  }
  return Boolean(target.closest('[role="combobox"], [role="textbox"], .p-select, .p-multiselect, .p-datepicker'))
}

/** Reine Erkennungslogik (testbar): liefert den Code, wenn die Folge wie ein Scan aussah. */
export function createScanDetector(maxGap = SCAN_MAX_GAP_MS, minLength = SCAN_MIN_LENGTH) {
  let buffer = ''
  let last = 0
  return {
    key(event: Pick<KeyboardEvent, 'key' | 'ctrlKey' | 'altKey' | 'metaKey' | 'target'>, now: number): string | null {
      if (event.ctrlKey || event.altKey || event.metaKey || isEditable(event.target)) {
        buffer = ''
        return null
      }
      const gap = now - last
      last = now
      if (event.key === 'Enter' || event.key === 'Tab') {
        const code = gap <= maxGap ? buffer : ''
        buffer = ''
        return code.length >= minLength ? code : null
      }
      if (event.key.length !== 1) return null
      // Jede Pause über maxGap beginnt eine neue Folge - Tippen von Hand kommt so nie auf minLength Zeichen.
      if (gap > maxGap) buffer = ''
      buffer += event.key
      return null
    },
  }
}

export function useScannerKeys(onScan: (code: string) => void, enabled: () => boolean) {
  const detector = createScanDetector()
  function handle(event: KeyboardEvent) {
    if (!enabled()) return
    const code = detector.key(event, performance.now())
    if (code) {
      event.preventDefault()
      onScan(code)
    }
  }
  onMounted(() => window.addEventListener('keydown', handle, true))
  onBeforeUnmount(() => window.removeEventListener('keydown', handle, true))
}

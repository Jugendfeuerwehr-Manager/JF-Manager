import { describe, expect, it } from 'vitest'
import { createScanDetector } from '../useScannerKeys'

function burst(text: string, gap: number, { target = document.body as EventTarget, end = 'Enter' } = {}) {
  const detector = createScanDetector()
  let now = 1000
  let code: string | null = null
  for (const key of [...text, end]) {
    now += gap
    code = detector.key({ key, ctrlKey: false, altKey: false, metaKey: false, target }, now)
  }
  return code
}

describe('hand scanner', () => {
  it('recognises a fast burst that ends with Enter or Tab', () => {
    expect(burst('JF-2041', 8)).toBe('JF-2041')
    expect(burst('40012345', 8, { end: 'Tab' })).toBe('40012345')
  })

  it('ignores typing by hand and short bursts', () => {
    expect(burst('40012345', 150)).toBeNull()
    expect(burst('123', 8)).toBeNull()
  })

  it('leaves input fields alone', () => {
    expect(burst('40012345', 8, { target: document.createElement('input') })).toBeNull()
    expect(burst('40012345', 8, { target: document.createElement('textarea') })).toBeNull()
  })

  it('starts again after a pause and skips the shift key', () => {
    const detector = createScanDetector()
    const press = (key: string, now: number) =>
      detector.key({ key, ctrlKey: false, altKey: false, metaKey: false, target: document.body }, now)
    press('x', 0)
    let now = 500
    let code: string | null = null
    for (const key of ['Shift', 'J', 'Shift', 'F', '-', '1', 'Enter']) code = press(key, (now += 5))
    expect(code).toBe('JF-1')
  })
})

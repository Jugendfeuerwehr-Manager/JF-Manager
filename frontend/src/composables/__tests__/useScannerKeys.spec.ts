import { describe, expect, it } from 'vitest'
import { createScanDetector } from '../useScannerKeys'

const key = (k: string, target: EventTarget | null = document.body) => ({ key: k, ctrlKey: false, altKey: false, metaKey: false, target })

function type(text: string, gap: number, target?: EventTarget | null) {
  const detector = createScanDetector()
  let now = 1000
  let result: string | null = null
  for (const ch of [...text, 'Enter']) {
    now += gap
    result = detector.key(key(ch, target), now)
  }
  return result
}

describe('Handscanner-Erkennung', () => {
  it('erkennt schnelle Folgen mit Enter als Scan', () => {
    expect(type('30001234', 8)).toBe('30001234')
  })
  it('ignoriert Tippen von Hand', () => {
    expect(type('30001234', 150)).toBeNull()
  })
  it('ignoriert kurze Folgen und alles in Eingabefeldern', () => {
    expect(type('123', 8)).toBeNull()
    const input = document.createElement('input')
    expect(type('30001234', 8, input)).toBeNull()
  })
  it('beginnt nach einer Pause neu', () => {
    const detector = createScanDetector()
    detector.key(key('x'), 0)
    let now = 500
    let result: string | null = null
    for (const ch of [...'GAS-0412', 'Enter']) result = detector.key(key(ch), (now += 5))
    expect(result).toBe('GAS-0412')
  })
})

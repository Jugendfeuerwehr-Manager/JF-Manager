import { expect, type Locator, type Page } from '@playwright/test'

/**
 * Playwright's browser has no on-screen keyboard. This stands in for one the way iOS and Android report it:
 * only the visual viewport gets smaller, the page itself keeps its height.
 */
export async function installKeyboard(page: Page) {
  await page.addInitScript(() => {
    const viewport = Object.assign(new EventTarget(), { width: innerWidth, height: innerHeight, offsetTop: 0, offsetLeft: 0, pageTop: 0, pageLeft: 0, scale: 1 })
    Object.defineProperty(window, 'visualViewport', { value: viewport, configurable: true })
  })
}

async function setVisible(page: Page, top: number, height: number) {
  await page.evaluate(([offsetTop, visible]) => {
    Object.assign(window.visualViewport!, { offsetTop, height: visible })
    window.visualViewport!.dispatchEvent(new Event('resize'))
  }, [top, height] as const)
}

/** Opens the keyboard over the lower half; `pannedBy` is how far iOS has moved the page up to show the field. */
export async function openKeyboard(page: Page, pannedBy = 0) {
  const visible = { top: pannedBy, height: Math.round(page.viewportSize()!.height * 0.5) }
  await setVisible(page, visible.top, visible.height)
  return { top: visible.top, bottom: visible.top + visible.height }
}

export async function closeKeyboard(page: Page) {
  await setVisible(page, 0, page.viewportSize()!.height)
}

export async function expectAboveKeyboard(element: Locator, visible: { top: number, bottom: number }) {
  await expect.poll(async () => {
    const box = await element.boundingBox()
    return !!box && box.y >= visible.top - 1 && box.y + box.height <= visible.bottom + 1
  }, { message: 'liegt vollständig im sichtbaren Bereich über der Tastatur' }).toBe(true)
}

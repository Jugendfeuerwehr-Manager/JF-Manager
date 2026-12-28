import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { watchKeyboard } from '../keyboardViewport'

const SCREEN = 800
const root = document.documentElement
let viewport: EventTarget & { height: number, offsetTop: number, scale: number }
let stop: () => void

function show(height: number, offsetTop = 0, scale = 1) {
  Object.assign(viewport, { height, offsetTop, scale })
  viewport.dispatchEvent(new Event('resize'))
}

const visiblePart = () => root.classList.contains('keyboard-open')
  ? [root.style.getPropertyValue('--jf-visible-top'), root.style.getPropertyValue('--jf-visible-height')]
  : null

describe('watchKeyboard', () => {
  beforeEach(() => {
    viewport = Object.assign(new EventTarget(), { height: SCREEN, offsetTop: 0, scale: 1 })
    vi.stubGlobal('visualViewport', viewport)
    vi.spyOn(root, 'clientHeight', 'get').mockReturnValue(SCREEN)
    Element.prototype.scrollIntoView = vi.fn()
    document.body.innerHTML = '<input id="page"><div class="p-dialog-mask"><input id="field"><button>Speichern</button></div>'
    stop = watchKeyboard()
  })
  afterEach(() => {
    stop()
    vi.restoreAllMocks()
    vi.unstubAllGlobals()
  })

  it('fits windows into the visible part, also after iOS has moved the page', () => {
    document.getElementById('field')!.focus()
    show(450)
    expect(visiblePart()).toEqual(['0px', '450px'])
    show(450, 120)
    expect(visiblePart()).toEqual(['120px', '450px'])
    show(SCREEN)
    expect(visiblePart()).toBeNull()
  })

  it('does not move the window while a button is being tapped', () => {
    document.getElementById('field')!.focus()
    show(450)
    document.querySelector('button')!.focus()
    expect(visiblePart()).toEqual(['0px', '450px'])
  })

  it('ignores fields of the page, the bars of the browser and zooming', () => {
    document.getElementById('page')!.focus()
    show(450)
    expect(visiblePart()).toBeNull()
    document.getElementById('field')!.focus()
    expect(visiblePart()).not.toBeNull()
    show(SCREEN - 80)
    expect(visiblePart()).toBeNull()
    show(SCREEN / 2, 0, 2)
    expect(visiblePart()).toBeNull()
  })
})

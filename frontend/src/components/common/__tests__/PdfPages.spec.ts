import { flushPromises, mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'

const getDocument = vi.fn()
vi.mock('pdfjs-dist', () => ({ GlobalWorkerOptions: {}, getDocument: (...args: unknown[]) => getDocument(...args) }))
vi.mock('pdfjs-dist/build/pdf.worker.min.mjs?url', () => ({ default: '/pdf.worker.js' }))

import PdfPages from '../PdfPages.vue'

class FakeObserver {
  observe() {}
  disconnect() {}
}

function pdfDocument(pages: number) {
  const page = { getViewport: () => ({ width: 595, height: 842 }), render: () => ({ promise: Promise.resolve() }) }
  return { promise: Promise.resolve({ numPages: pages, getPage: async () => page }), destroy: vi.fn() }
}

describe('PdfPages', () => {
  beforeEach(() => {
    getDocument.mockReset()
    vi.stubGlobal('IntersectionObserver', FakeObserver)
  })

  it('übergibt pdf.js die Bytes statt einer blob:-Adresse, die die CSP (connect-src) sperrt (#75)', async () => {
    getDocument.mockReturnValue(pdfDocument(2))
    const wrapper = mount(PdfPages, { props: { data: new Blob(['%PDF-1.4 Inhalt'], { type: 'application/pdf' }) } })
    await vi.waitFor(() => expect(getDocument).toHaveBeenCalledTimes(1))
    await flushPromises()
    const options = getDocument.mock.calls[0]?.[0] as { data: Uint8Array }
    expect(options).not.toHaveProperty('url')
    expect(new TextDecoder().decode(options.data)).toBe('%PDF-1.4 Inhalt')
    expect(wrapper.text()).toContain('2 Seiten')
    wrapper.unmount()
  })

  it('meldet ein unlesbares PDF verständlich', async () => {
    getDocument.mockImplementation(() => ({ promise: Promise.reject(new Error('Invalid PDF')), destroy: vi.fn() }))
    const wrapper = mount(PdfPages, { props: { data: new Blob(['kaputt']) } })
    await vi.waitFor(() => expect(getDocument).toHaveBeenCalled())
    await flushPromises()
    expect(wrapper.get('[role="alert"]').text()).toContain('nicht anzeigen')
    wrapper.unmount()
  })
})

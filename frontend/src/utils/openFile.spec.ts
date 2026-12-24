import { describe, expect, it, vi, beforeEach } from 'vitest'

const get = vi.fn()
vi.mock('@/api', () => ({ default: { get: (...args: unknown[]) => get(...args) } }))

import { closeFileViewer, fileViewer, openApiFile, sniff } from './openFile'

describe('sniff', () => {
  it('erkennt PDF und Bilder am Inhalt, nicht am gemeldeten Typ', async () => {
    expect((await sniff(new Blob(['%PDF-1.4 …'], { type: 'application/octet-stream' }))).kind).toBe('pdf')
    expect((await sniff(new Blob([new Uint8Array([0xff, 0xd8, 0xff, 0xe0])]))).type).toBe('image/jpeg')
    // Ein als Bild gemeldetes HTML wird nicht als Bild gezeigt.
    expect(await sniff(new Blob(['<html>'], { type: 'image/png' }))).toEqual({ kind: 'other', type: 'application/octet-stream' })
  })
})

describe('openApiFile', () => {
  beforeEach(() => {
    closeFileViewer()
    get.mockReset()
    URL.createObjectURL = vi.fn(() => 'blob:viewer')
    URL.revokeObjectURL = vi.fn()
  })

  it('zeigt die Datei in der Vorschau statt ein Pop-up zu öffnen', async () => {
    const open = vi.spyOn(window, 'open')
    get.mockResolvedValue({ data: new Blob(['%PDF-1.5'], { type: 'application/pdf' }) })
    await openApiFile('/equipment/reports/3/file/', 'application/pdf', 'Bericht.pdf')
    expect(open).not.toHaveBeenCalled()
    expect(fileViewer).toMatchObject({ open: true, loading: false, kind: 'pdf', url: 'blob:viewer', name: 'Bericht.pdf', error: '' })
    // Die PDF-Ansicht bekommt den Inhalt; eine blob:-Adresse dürfte pdf.js unter der CSP nicht laden (#75).
    expect(fileViewer.blob).toBeInstanceOf(Blob)
    expect(fileViewer.blob?.type).toBe('application/pdf')
    closeFileViewer()
    expect(URL.revokeObjectURL).toHaveBeenCalledWith('blob:viewer')
    expect(fileViewer.open).toBe(false)
    expect(fileViewer.blob).toBeNull()
  })

  it('meldet einen Ladefehler verständlich', async () => {
    get.mockRejectedValue(new Error('404'))
    await openApiFile('/equipment/inspections/1/attachments/9/', 'application/pdf', 'Fehlt.pdf')
    expect(fileViewer.open).toBe(true)
    expect(fileViewer.error).toContain('nicht geladen')
  })
})

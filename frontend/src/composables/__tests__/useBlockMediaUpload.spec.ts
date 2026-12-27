import { beforeEach, describe, expect, it, vi } from 'vitest'
import { ref } from 'vue'
import { useBlockMediaUpload } from '../useBlockMediaUpload'

const mocks = vi.hoisted(() => ({ upload: vi.fn(), toast: vi.fn() }))
vi.mock('@/api/training', () => ({ libraryApi: { uploadImage: mocks.upload }, trainingBlocksApi: { uploadImage: mocks.upload } }))
vi.mock('primevue/usetoast', () => ({ useToast: () => ({ add: mocks.toast }) }))

const file = new File(['x'], 'foto.png', { type: 'image/png' })

describe('useBlockMediaUpload', () => {
  beforeEach(() => vi.clearAllMocks())

  it('reports why an image was refused', async () => {
    mocks.upload.mockRejectedValue({ response: { status: 400, data: { detail: 'Bild zu groß (max 20 MB).' } } })
    expect(await useBlockMediaUpload('library', ref(1)).uploadImage(file)).toBeNull()
    expect(mocks.toast).toHaveBeenCalledWith(expect.objectContaining({ severity: 'error', detail: 'Bild zu groß (max 20 MB).' }))
  })

  it('asks to save the block first', async () => {
    expect(await useBlockMediaUpload('library', ref(null)).uploadImage(file)).toBeNull()
    expect(mocks.upload).not.toHaveBeenCalled()
    expect(mocks.toast).toHaveBeenCalledWith(expect.objectContaining({ detail: 'Bitte speichere den Baustein zuerst.' }))
  })
})

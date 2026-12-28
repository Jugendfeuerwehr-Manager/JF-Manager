import type { Ref } from 'vue'
import type { Editor } from '@tiptap/core'
import { libraryApi, trainingBlocksApi } from '@/api/training'
import type { TrainingMedia } from '@/types/training'
import { getApiErrorMessage } from '@/utils/apiError'
import { useToast } from 'primevue/usetoast'

/**
 * Reusable composable for uploading images into block rich-text editors.
 * Shared by LibraryBlockForm and BlockEditDialog.
 */
export function useBlockMediaUpload(
  blockType: 'library' | 'training',
  blockId: Ref<number | null>
) {
  const api = blockType === 'library' ? libraryApi : trainingBlocksApi

  const toast = useToast()

  function reportFailure(detail: string) {
    toast.add({ severity: 'error', summary: 'Bild nicht hochgeladen', detail, life: 8000 })
  }

  /** Uploads one image; a failure is shown and answered with `null`, so further images still upload. */
  async function uploadImage(file: File): Promise<TrainingMedia | null> {
    if (!blockId.value) {
      reportFailure('Bitte speichere den Baustein zuerst.')
      return null
    }
    try {
      return (await api.uploadImage(blockId.value, file)).data
    } catch (err) {
      reportFailure(getApiErrorMessage(err, `„${file.name}“ konnte nicht hochgeladen werden.`))
      return null
    }
  }

  /**
   * Handle a DragEvent on the editor container.
   * If the dragged item is an image file, upload it and embed via Tiptap.
   * Returns true if the event was handled (so the caller can preventDefault).
   */
  async function handleEditorDrop(
    editor: Editor,
    event: DragEvent
  ): Promise<boolean> {
    const files = event.dataTransfer?.files
    if (!files || files.length === 0) return false

    const imageFiles = Array.from(files).filter((f) => f.type.startsWith('image/'))
    if (imageFiles.length === 0) return false

    event.preventDefault()

    for (const file of imageFiles) {
      const media = await uploadImage(file)
      if (!media) continue
      // Get drop position
      const coords = { left: event.clientX, top: event.clientY }
      const pos = editor.view.posAtCoords(coords)?.pos
      if (pos !== undefined) {
        editor.chain().focus().insertContentAt(pos, {
          type: 'image',
          attrs: { src: media.url, alt: media.original_filename },
        }).run()
      } else {
        editor.chain().focus().setImage({ src: media.url, alt: media.original_filename }).run()
      }
    }
    return true
  }

  /**
   * Handles paste events with image data (e.g. pasting screenshots).
   */
  async function handleEditorPaste(
    editor: Editor,
    event: ClipboardEvent
  ): Promise<boolean> {
    const items = event.clipboardData?.items
    if (!items) return false

    const imageItems = Array.from(items).filter((i) => i.type.startsWith('image/'))
    if (imageItems.length === 0) return false

    event.preventDefault()

    for (const item of imageItems) {
      const file = item.getAsFile()
      if (!file) continue
      const media = await uploadImage(file)
      if (media) editor.chain().focus().setImage({ src: media.url, alt: 'Eingefügtes Bild' }).run()
    }
    return true
  }

  return { uploadImage, handleEditorDrop, handleEditorPaste }
}

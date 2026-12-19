import { ref, shallowRef, watch, type Ref } from 'vue'
import { mediaBlob, privateMediaPath } from '@/utils/privateMedia'

export function usePrivateMedia(source: Ref<string | null | undefined>, pdf = false) {
  return usePrivateMediaFile(source, pdf).url
}

/** Wie usePrivateMedia, zusätzlich mit dem geladenen Inhalt (für pdf.js, das keine blob:-Adresse laden darf). */
export function usePrivateMediaFile(source: Ref<string | null | undefined>, pdf = false) {
  const resolved = ref<string>()
  const blob = shallowRef<Blob>()
  watch(source, async (value, _old, onCleanup) => {
    resolved.value = undefined
    blob.value = undefined
    if (!value) return
    // Local upload previews and external images never receive API credentials.
    if (!privateMediaPath(value)) {
      if (/^(https?:|blob:|data:image\/(png|jpeg|gif|webp);)/i.test(value)) resolved.value = value
      return
    }
    const controller = new AbortController()
    let objectUrl: string | undefined
    onCleanup(() => {
      controller.abort()
      if (objectUrl) URL.revokeObjectURL(objectUrl)
    })
    try {
      const file = await mediaBlob(value, controller.signal)
      const allowed = ['image/png', 'image/jpeg', 'image/gif', 'image/webp', ...(pdf ? ['application/pdf'] : [])]
      if (controller.signal.aborted || !allowed.includes(file.type)) return
      objectUrl = URL.createObjectURL(file)
      resolved.value = objectUrl
      blob.value = file
    } catch {
      // Keep an empty preview when permission was revoked or the file disappeared.
    }
  }, { immediate: true })
  return { url: resolved, blob }
}

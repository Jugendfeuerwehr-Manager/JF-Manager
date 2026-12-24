import { markRaw, reactive } from 'vue'
import apiClient from '@/api'
import { mediaBlob } from '@/utils/privateMedia'

/**
 * Datei aus der API (mit Anmeldung) in der Dateivorschau der App zeigen.
 *
 * Früher wurde ein neuer Tab mit einer blob:-Adresse geöffnet. Das scheitert je nach Browser an Pop-up-Blockern,
 * der geerbten Sicherheitsrichtlinie oder daran, dass mobile Browser PDFs gar nicht im Tab anzeigen. Die Vorschau
 * (components/common/FileViewer.vue, einmal in App.vue) zeigt PDFs und Bilder direkt und bietet immer
 * „Herunterladen“ und „In neuem Tab öffnen“ als Ausweg an.
 */
export type ViewerKind = 'pdf' | 'image' | 'other'

export const fileViewer = reactive({
  open: false,
  loading: false,
  error: '',
  name: '',
  url: '',
  /** Inhalt für die PDF-Ansicht (pdf.js liest die Bytes, nicht die blob:-Adresse). */
  blob: null as Blob | null,
  kind: 'other' as ViewerKind,
  /** Anhang (members.Attachment), wenn die Datei einer ist: dann gibt es Versionen und ggf. Markieren. */
  attachmentId: null as number | null,
  /** Angezeigte Fassung, wenn nicht die aktuelle (Nummer). */
  versionNumber: null as number | null,
  source: '',
  /** API-Pfad der aktuellen Fassung, wenn die Datei über die API statt über eine Medienadresse kommt. */
  apiPath: '',
})

export interface AttachmentVersionRow { id: number | null; number: number; since: string | null; by: string; note: string; size: number | null; current: boolean }

export const attachmentVersions = {
  list: (id: number) => apiClient.get<{ versions: AttachmentVersionRow[]; may_change: boolean }>(`/attachments/${id}/versions/`),
  replace: (id: number, file: Blob, name: string, note: string) => {
    const form = new FormData()
    form.append('file', file, name)
    form.append('note', note)
    // Standard-Header des Clients ist JSON - ohne Umstellung kommt die Datei als kaputtes JSON an.
    return apiClient.post(`/attachments/${id}/replace/`, form, { headers: { 'Content-Type': 'multipart/form-data' } })
  },
  restore: (id: number, versionId: number) => apiClient.post(`/attachments/${id}/versions/${versionId}/restore/`),
}

/** Eine frühere Fassung desselben Anhangs in der Vorschau zeigen. */
export function openAttachmentVersion(row: AttachmentVersionRow): Promise<void> {
  const id = fileViewer.attachmentId
  if (!id) return Promise.resolve()
  const { name, source, apiPath } = fileViewer
  if (row.current || row.id === null) {
    if (apiPath) return show(name, async () => (await apiClient.get<Blob>(apiPath, { responseType: 'blob' })).data, { attachmentId: id, apiPath })
    return show(name, () => mediaBlob(source), { attachmentId: id, source })
  }
  return show(
    name,
    async () => (await apiClient.get<Blob>(`/attachments/${id}/versions/${row.id}/file/`, { responseType: 'blob' })).data,
    { attachmentId: id, source, apiPath, versionNumber: row.number }
  )
}

const IMAGE_TYPES = ['image/png', 'image/jpeg', 'image/gif', 'image/webp']

export function readBytes(blob: Blob): Promise<ArrayBuffer> {
  if (typeof blob.arrayBuffer === 'function') return blob.arrayBuffer()
  return new Promise((resolve, reject) => {
    const reader = new FileReader()
    reader.onload = () => resolve(reader.result as ArrayBuffer)
    reader.onerror = () => reject(reader.error)
    reader.readAsArrayBuffer(blob)
  })
}

/** Art der Datei nach ihrem Inhalt, nicht nach Endung oder gemeldetem Typ. */
export async function sniff(blob: Blob): Promise<{ kind: ViewerKind; type: string }> {
  const head = new Uint8Array(await readBytes(blob.slice(0, 12)))
  const ascii = String.fromCharCode(...head)
  if (ascii.startsWith('%PDF-')) return { kind: 'pdf', type: 'application/pdf' }
  if (head[0] === 0x89 && ascii.slice(1, 4) === 'PNG') return { kind: 'image', type: 'image/png' }
  if (head[0] === 0xff && head[1] === 0xd8 && head[2] === 0xff) return { kind: 'image', type: 'image/jpeg' }
  if (ascii.startsWith('GIF8')) return { kind: 'image', type: 'image/gif' }
  if (ascii.startsWith('RIFF') && ascii.slice(8, 12) === 'WEBP') return { kind: 'image', type: 'image/webp' }
  return { kind: 'other', type: IMAGE_TYPES.includes(blob.type) ? 'application/octet-stream' : blob.type || 'application/octet-stream' }
}

export function closeFileViewer(): void {
  if (fileViewer.url) URL.revokeObjectURL(fileViewer.url)
  Object.assign(fileViewer, { open: false, loading: false, error: '', name: '', url: '', blob: null, kind: 'other', attachmentId: null, versionNumber: null, source: '', apiPath: '' })
}

/** Datei über die API zeigen; mit ``attachmentId`` (Anhang) gibt es auch Versionen und Markieren. */
export function openApiFile(path: string, _mime = 'application/pdf', name = 'Dokument', attachmentId?: number): Promise<void> {
  const extra = attachmentId ? { attachmentId, apiPath: path } : {}
  return show(name, async () => (await apiClient.get<Blob>(path, { responseType: 'blob' })).data, extra)
}

/**
 * Anhang über seine Medienadresse (``file_url``/``preview_url`` aus der API) in derselben Vorschau zeigen.
 * Einzige Stelle der App für PDF-/Bild-Vorschauen – keine eigenen Dialoge oder iframes je Seite.
 */
export function openMediaFile(source: string, name = 'Dokument', attachmentId?: number): Promise<void> {
  return show(name, () => mediaBlob(source), { attachmentId: attachmentId ?? null, source })
}

async function show(
  name: string,
  load: () => Promise<Blob>,
  extra: { attachmentId?: number | null; source?: string; apiPath?: string; versionNumber?: number | null } = {}
): Promise<void> {
  closeFileViewer()
  Object.assign(fileViewer, { open: true, loading: true, name, attachmentId: null, versionNumber: null, source: '', apiPath: '', ...extra })
  try {
    const data = await load()
    const { kind, type } = await sniff(data)
    if (!fileViewer.open) return
    const blob = new Blob([data], { type })
    fileViewer.blob = markRaw(blob)
    fileViewer.url = URL.createObjectURL(blob)
    fileViewer.kind = kind
  } catch {
    fileViewer.error = 'Die Datei konnte nicht geladen werden. Vielleicht wurde sie entfernt oder die Berechtigung fehlt.'
  } finally {
    fileViewer.loading = false
  }
}

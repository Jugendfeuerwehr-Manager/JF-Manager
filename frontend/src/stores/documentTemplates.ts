import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { documentsApi } from '@/api/documents'
import { membersApi, type MemberListParams } from '@/api/members'
import type {
  DocumentPlaceholders,
  DocumentSampleKind,
  DocumentTemplate,
  DocumentTemplateInput,
} from '@/types/documents'
import { getApiErrorMessage, readBlobError } from '@/utils/apiError'
import { toIsoDateLocal } from '@/utils/dateParsing'
import { downloadBlob } from '@/utils/downloadBlob'

/** Same limit as `MAX_MEMBERS` in backend/documents/services/generation.py. */
export const MAX_DOCUMENT_MEMBERS = 200

const SAMPLE_FILES: Record<DocumentSampleKind, string> = {
  letter: 'Beispiel Serienbrief.docx',
  certificate: 'Beispiel Urkunde.docx',
  slides: 'Beispiel Urkunde.pptx',
  confirmation: 'Einsatzbestätigung.docx',
  demo: 'Alle Möglichkeiten.docx',
}

/** The result has the format of its template. */
export function isPresentation(template: DocumentTemplate): boolean {
  return /\.pptx$/i.test(template.original_filename)
}

export const useDocumentTemplatesStore = defineStore('documentTemplates', () => {
  const templates = ref<DocumentTemplate[]>([])
  const placeholders = ref<DocumentPlaceholders | null>(null)
  const loading = ref(false)
  const saving = ref(false)
  const generating = ref(false)
  const error = ref<string | null>(null)

  const activeTemplates = computed(() => templates.value.filter((template) => template.is_active && template.kind === 'member'))

  async function fetchTemplates() {
    loading.value = true
    error.value = null
    try {
      templates.value = (await documentsApi.list()).data.results
    } catch (e) {
      error.value = getApiErrorMessage(e, 'Vorlagen konnten nicht geladen werden')
    } finally {
      loading.value = false
    }
  }

  async function fetchPlaceholders() {
    try {
      placeholders.value = (await documentsApi.placeholders()).data
    } catch (e) {
      error.value = getApiErrorMessage(e, 'Platzhalter konnten nicht geladen werden')
    }
  }

  /** Returns whether the template was saved; otherwise `error` says why. */
  async function save(data: DocumentTemplateInput, id?: number): Promise<boolean> {
    saving.value = true
    error.value = null
    try {
      const saved = (id ? await documentsApi.update(id, data) : await documentsApi.create(data)).data
      const others = templates.value.filter((template) => template.id !== saved.id)
      templates.value = [...others, saved].sort((a, b) => a.name.localeCompare(b.name, 'de'))
      return true
    } catch (e) {
      error.value = getApiErrorMessage(e, 'Vorlage konnte nicht gespeichert werden')
      return false
    } finally {
      saving.value = false
    }
  }

  async function remove(id: number) {
    error.value = null
    try {
      await documentsApi.remove(id)
      templates.value = templates.value.filter((template) => template.id !== id)
    } catch (e) {
      error.value = getApiErrorMessage(e, 'Vorlage konnte nicht gelöscht werden')
    }
  }

  async function saveFile(load: () => Promise<{ data: Blob }>, filename: string, fallback: string) {
    error.value = null
    try {
      downloadBlob((await load()).data, filename)
      return true
    } catch (e) {
      error.value = getApiErrorMessage(await readBlobError(e), fallback)
      return false
    }
  }

  function downloadTemplate(template: DocumentTemplate) {
    return saveFile(
      () => documentsApi.download(template.id),
      template.original_filename,
      'Vorlage konnte nicht geladen werden',
    )
  }

  function downloadSample(kind: DocumentSampleKind) {
    return saveFile(() => documentsApi.sample(kind), SAMPLE_FILES[kind], 'Beispiel konnte nicht geladen werden')
  }

  /** `members`: chosen ids, or the filters of the member list for all matches. */
  async function generate(template: DocumentTemplate, members: number[] | MemberListParams): Promise<boolean> {
    generating.value = true
    try {
      return await saveFile(
        async () => documentsApi.generate(template.id, await memberIds(members)),
        `${template.name.replace(/[\\/:*?"<>|]+/g, ' ').trim()} ${toIsoDateLocal(new Date())}${isPresentation(template) ? '.pptx' : '.docx'}`,
        'Dokument konnte nicht erstellt werden',
      )
    } finally {
      generating.value = false
    }
  }

  async function memberIds(members: number[] | MemberListParams): Promise<number[]> {
    if (Array.isArray(members)) return members
    // One more than allowed: the server then refuses instead of leaving members out silently.
    const params = { ...members, offset: 0, limit: MAX_DOCUMENT_MEMBERS + 1 }
    return (await membersApi.list(params)).data.results.map((member) => member.id)
  }

  function clearError() {
    error.value = null
  }

  return {
    templates,
    activeTemplates,
    placeholders,
    loading,
    saving,
    generating,
    error,
    fetchTemplates,
    fetchPlaceholders,
    save,
    remove,
    downloadTemplate,
    downloadSample,
    generate,
    clearError,
  }
})

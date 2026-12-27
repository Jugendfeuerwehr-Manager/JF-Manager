import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { admissionFormsApi, admissionTextBlocksApi } from '@/api/admissions'
import type {
  AdmissionForm,
  AdmissionFormCreate,
  AdmissionFormUpdate,
  AdmissionFormVersion,
  AdmissionTextBlock,
  BuilderReferences,
  TextBlockDeletionImpact,
  FormSchema
} from '@/types/admissions'
import { getApiErrorMessage } from '@/utils/apiError'
import { cachedLoader } from '@/utils/responseCache'
import { cloneSchema } from '@/utils/admissionSchema'

const HISTORY_LIMIT = 100

export const useAdmissionFormsStore = defineStore('admissionForms', () => {
  const forms = ref<AdmissionForm[]>([])
  const current = ref<AdmissionForm | null>(null)
  const versions = ref<AdmissionFormVersion[]>([])
  const references = ref<BuilderReferences | null>(null)
  const textBlocks = ref<AdmissionTextBlock[]>([])
  const loading = ref(false)
  const saving = ref(false)
  const error = ref<string | null>(null)

  // Draft editing with undo/redo; the server copy is ``current.draft_schema``.
  const draft = ref<FormSchema>({ pages: [] })
  const past = ref<FormSchema[]>([])
  const future = ref<FormSchema[]>([])
  const dirty = ref(false)

  const canUndo = computed(() => past.value.length > 0)
  const canRedo = computed(() => future.value.length > 0)

  const loadForms = cachedLoader({
    name: 'admissionForms',
    request: (params?: { department?: number }) => admissionFormsApi.list({ ...params, limit: 200 }),
    apply: (data) => { forms.value = data.results },
    loading,
    error,
    message: 'Formulare konnten nicht geladen werden',
  })

  async function fetchForms(params?: { department?: number }) {
    await loadForms(params).catch(() => undefined)
  }

  function adopt(form: AdmissionForm) {
    current.value = form
    draft.value = cloneSchema(form.draft_schema)
    past.value = []
    future.value = []
    dirty.value = false
  }

  async function openForm(id: number) {
    loading.value = true
    error.value = null
    try {
      // References depend on the form: organisation forms only offer organisation-wide fields.
      const [form, refs, blocks] = await Promise.all([
        admissionFormsApi.get(id),
        admissionFormsApi.references(id),
        admissionTextBlocksApi.list()
      ])
      references.value = refs.data
      textBlocks.value = blocks.data.results
      adopt(form.data)
    } catch (e) {
      error.value = getApiErrorMessage(e, 'Formular konnte nicht geladen werden')
    } finally {
      loading.value = false
    }
  }

  async function refreshReferences() {
    if (!current.value) return
    try {
      references.value = (await admissionFormsApi.references(current.value.id)).data
    } catch (e) {
      error.value = getApiErrorMessage(e, 'Bausteine konnten nicht geladen werden')
    }
  }

  async function createForm(data: AdmissionFormCreate) {
    error.value = null
    try {
      const form = (await admissionFormsApi.create(data)).data
      forms.value = [...forms.value, form]
      return form
    } catch (e) {
      error.value = getApiErrorMessage(e, 'Formular konnte nicht angelegt werden')
      throw e
    }
  }

  function clearError() {
    error.value = null
  }

  async function deleteForm(id: number) {
    saving.value = true
    error.value = null
    try {
      await admissionFormsApi.remove(id)
      forms.value = forms.value.filter((form) => form.id !== id)
      if (current.value?.id === id) {
        current.value = null
        draft.value = { pages: [] }
        past.value = []
        future.value = []
        dirty.value = false
      }
    } catch (e) {
      error.value = getApiErrorMessage(e, 'Formular konnte nicht gelöscht werden')
      throw e
    } finally {
      saving.value = false
    }
  }

  function edit(next: FormSchema) {
    if (next === draft.value) return
    past.value = [...past.value.slice(-HISTORY_LIMIT + 1), draft.value]
    future.value = []
    draft.value = next
    dirty.value = true
  }

  function undo() {
    const previous = past.value.at(-1)
    if (!previous) return
    future.value = [draft.value, ...future.value]
    past.value = past.value.slice(0, -1)
    draft.value = previous
    dirty.value = true
  }

  function redo() {
    const next = future.value[0]
    if (!next) return
    past.value = [...past.value, draft.value]
    future.value = future.value.slice(1)
    draft.value = next
    dirty.value = true
  }

  async function saveSettings(data: AdmissionFormUpdate) {
    if (!current.value) return
    return persist({ ...data })
  }

  async function saveDraft() {
    if (!current.value || !dirty.value) return current.value
    return persist({ draft_schema: draft.value })
  }

  async function persist(data: AdmissionFormUpdate) {
    if (!current.value) return
    saving.value = true
    error.value = null
    try {
      const saved = (await admissionFormsApi.update(current.value.id, data)).data
      current.value = saved
      if ('draft_schema' in data) dirty.value = false
      forms.value = forms.value.map((form) => (form.id === saved.id ? saved : form))
      return saved
    } catch (e) {
      error.value = getApiErrorMessage(e, 'Formular konnte nicht gespeichert werden')
      throw e
    } finally {
      saving.value = false
    }
  }

  async function publish(changeNote = '') {
    if (!current.value) return
    await saveDraft()
    saving.value = true
    error.value = null
    try {
      const version = (await admissionFormsApi.publish(current.value.id, changeNote)).data
      current.value = (await admissionFormsApi.get(current.value.id)).data
      versions.value = [version, ...versions.value]
      return version
    } catch (e) {
      error.value = getApiErrorMessage(e, 'Formular konnte nicht veröffentlicht werden')
      throw e
    } finally {
      saving.value = false
    }
  }

  const loadTextBlocks = cachedLoader({
    name: 'admissionTextBlocks',
    request: () => admissionTextBlocksApi.list(),
    apply: (data) => { textBlocks.value = data.results },
    loading,
    error,
    message: 'Textbausteine konnten nicht geladen werden',
  })

  async function fetchTextBlocks() {
    await loadTextBlocks().catch(() => undefined)
  }

  async function saveTextBlock(data: Pick<AdmissionTextBlock, 'title' | 'body' | 'department'>, id?: number) {
    saving.value = true
    error.value = null
    try {
      if (id === undefined) {
        const created = (await admissionTextBlocksApi.create(data)).data
        textBlocks.value = [...textBlocks.value, created].sort((a, b) => a.title.localeCompare(b.title, 'de'))
        return created
      }
      const updated = (await admissionTextBlocksApi.update(id, { title: data.title, body: data.body })).data
      textBlocks.value = textBlocks.value.map((block) => (block.id === id ? updated : block))
      return updated
    } catch (e) {
      error.value = getApiErrorMessage(e, 'Textbaustein konnte nicht gespeichert werden')
      throw e
    } finally {
      saving.value = false
    }
  }

  async function fetchTextBlockDeletionImpact(id: number): Promise<TextBlockDeletionImpact> {
    saving.value = true
    error.value = null
    try {
      return (await admissionTextBlocksApi.deletionImpact(id)).data
    } catch (e) {
      error.value = getApiErrorMessage(e, 'Auswirkungen des Löschens konnten nicht geladen werden')
      throw e
    } finally {
      saving.value = false
    }
  }

  /** Deletes the block; drafts that use it keep its text as fixed text (server side). */
  async function deleteTextBlock(id: number) {
    saving.value = true
    error.value = null
    try {
      await admissionTextBlocksApi.remove(id)
      textBlocks.value = textBlocks.value.filter((block) => block.id !== id)
    } catch (e) {
      error.value = getApiErrorMessage(e, 'Textbaustein konnte nicht gelöscht werden')
      throw e
    } finally {
      saving.value = false
    }
  }

  async function fetchVersions() {
    if (!current.value) return
    try {
      versions.value = (await admissionFormsApi.versions(current.value.id)).data
    } catch (e) {
      error.value = getApiErrorMessage(e, 'Versionen konnten nicht geladen werden')
    }
  }

  return {
    forms,
    current,
    versions,
    references,
    textBlocks,
    loading,
    saving,
    error,
    draft,
    dirty,
    canUndo,
    canRedo,
    fetchForms,
    openForm,
    refreshReferences,
    createForm,
    deleteForm,
    clearError,
    edit,
    undo,
    redo,
    saveSettings,
    saveDraft,
    publish,
    fetchVersions,
    fetchTextBlocks,
    saveTextBlock,
    fetchTextBlockDeletionImpact,
    deleteTextBlock
  }
})

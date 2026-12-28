import { defineStore } from 'pinia'
import { ref } from 'vue'
import { operationsApi } from '@/api/operations'
import type { ReportTemplate, ReportTemplateOptions, ReportTextBlock } from '@/types/operations'
import { classifyApiError, getApiErrorMessage, type ApiErrorKind } from '@/utils/apiError'

export const useReportTemplatesStore = defineStore('reportTemplates', () => {
  const templates = ref<ReportTemplate[]>([])
  const textBlocks = ref<ReportTextBlock[]>([])
  const options = ref<ReportTemplateOptions>({ targets: [], departments: [], organization: false, placeholders: {} })
  const current = ref<ReportTemplate | null>(null)
  const loading = ref(false)
  const loadError = ref<ApiErrorKind | null>(null)
  const busy = ref(false)
  const error = ref<string | null>(null)

  async function load(request: () => Promise<void>) {
    loading.value = true
    loadError.value = null
    try {
      await request()
    } catch (err) {
      loadError.value = classifyApiError(err)
    } finally {
      loading.value = false
    }
  }

  async function change<T>(request: () => Promise<T>, fallback: string): Promise<T | null> {
    busy.value = true
    error.value = null
    try {
      return await request()
    } catch (err) {
      error.value = getApiErrorMessage(err, fallback)
      return null
    } finally {
      busy.value = false
    }
  }

  const fetchAll = () => load(async () => {
    const [list, blocks, choice] = await Promise.all([operationsApi.templates(), operationsApi.textBlocks(), operationsApi.templateOptions()])
    templates.value = list.data
    textBlocks.value = blocks.data
    options.value = choice.data
  })

  const open = (id: number) => load(async () => {
    current.value = null
    const [template, choice] = await Promise.all([operationsApi.template(id), operationsApi.templateOptions()])
    current.value = template.data
    options.value = choice.data
  })

  const create = (data: Partial<ReportTemplate>) =>
    change(async () => (await operationsApi.createTemplate(data)).data, 'Die Vorlage konnte nicht angelegt werden.')

  async function save(data: Partial<ReportTemplate>) {
    const id = current.value?.id
    if (!id) return false
    const saved = await change(async () => (await operationsApi.updateTemplate(id, data)).data, 'Die Vorlage konnte nicht gespeichert werden.')
    if (saved) current.value = saved
    return Boolean(saved)
  }

  async function publish() {
    const id = current.value?.id
    if (!id) return false
    const saved = await change(async () => (await operationsApi.publishTemplate(id)).data, 'Die Vorlage konnte nicht veröffentlicht werden.')
    if (saved) current.value = saved
    return Boolean(saved)
  }

  async function remove(id: number) {
    const done = await change(async () => { await operationsApi.removeTemplate(id); return true }, 'Die Vorlage konnte nicht entfernt werden.')
    if (done) templates.value = templates.value.filter((template) => template.id !== id)
    return Boolean(done)
  }

  async function installDefaults(department: number | null) {
    const result = await change(async () => (await operationsApi.installTemplates(department)).data, 'Die Standardvorlagen konnten nicht angelegt werden.')
    if (result) await fetchAll()
    return result?.created ?? null
  }

  async function saveTextBlock(data: Partial<ReportTextBlock>) {
    const saved = await change(async () => (await operationsApi.saveTextBlock(data)).data, 'Der Textbaustein konnte nicht gespeichert werden.')
    if (!saved) return false
    const others = textBlocks.value.filter((block) => block.id !== saved.id)
    textBlocks.value = [...others, saved].sort((a, b) => a.sort_order - b.sort_order || a.id - b.id)
    return true
  }

  async function removeTextBlock(id: number) {
    const done = await change(async () => { await operationsApi.removeTextBlock(id); return true }, 'Der Textbaustein konnte nicht entfernt werden.')
    if (done) textBlocks.value = textBlocks.value.filter((block) => block.id !== id)
    return Boolean(done)
  }

  return {
    templates, textBlocks, options, current, loading, loadError, busy, error,
    fetchAll, open, create, save, publish, remove, installDefaults, saveTextBlock, removeTextBlock,
  }
})

import { defineStore } from 'pinia'
import { ref } from 'vue'
import { accidentsApi } from '@/api/accidents'
import type { Accident, AccidentChange, AccidentInput, AccidentOptions, AccidentRow, AccidentSource } from '@/types/accidents'
import { classifyApiError, getApiErrorMessage, type ApiErrorKind } from '@/utils/apiError'

const PAGE = 50

/** Accident reports. Whoever may only report never gets a report back from the server. */
export const useAccidentsStore = defineStore('accidents', () => {
  const rows = ref<AccidentRow[]>([])
  const total = ref(0)
  const current = ref<Accident | null>(null)
  const options = ref<AccidentOptions | null>(null)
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
  const fetchList = (openOnly: boolean, more = false) => load(async () => {
    const { data } = await accidentsApi.list({ limit: PAGE, offset: more ? rows.value.length : 0, ...(openOnly ? { open: 1 } : {}) })
    rows.value = more ? [...rows.value, ...data.results] : data.results
    total.value = data.count
  })
  const open = (id: number) => {
    current.value = null
    return load(async () => { current.value = (await accidentsApi.get(id)).data })
  }
  const fetchOptions = (source: AccidentSource) => load(async () => { options.value = (await accidentsApi.options(source)).data })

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
  const submit = (data: AccidentInput) => change(async () => (await accidentsApi.create(data)).data, 'Die Meldung wurde nicht gesendet.')
  const update = (id: number, data: AccidentChange) => change(async () => {
    current.value = (await accidentsApi.update(id, data)).data
    return true
  }, 'Die Änderung wurde nicht gespeichert.')
  /** Health data must not stay in memory after leaving the page. */
  function forget() {
    current.value = null
  }

  return { rows, total, current, options, loading, loadError, busy, error, fetchList, open, fetchOptions, submit, update, forget }
})

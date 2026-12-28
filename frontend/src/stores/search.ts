import { defineStore } from 'pinia'
import { ref } from 'vue'
import { isCancel } from 'axios'
import { searchApi } from '@/api/search'
import { useDepartmentsStore } from '@/stores/departments'
import type { SearchKind, SearchPreview, SearchReference, SearchResponse, SearchResult } from '@/types/search'
import { getApiErrorMessage } from '@/utils/apiError'
import { readRecentRecords, rememberRecord } from '@/utils/recentRecords'

const keyOf = (reference: SearchReference) => `${reference.kind}:${reference.id}`

export const useSearchStore = defineStore('search', () => {
  const visible = ref(false)
  /** What the window searches for when it opens, e.g. a code from a hand scanner. */
  const startQuery = ref('')
  const kinds = ref<SearchKind[]>([])
  const response = ref<SearchResponse | null>(null)
  /** The query `response` answers; hits of an older one stay visible while loading. */
  const answeredQuery = ref('')
  const recent = ref<SearchResult[]>([])
  const loading = ref(false)
  const error = ref<string | null>(null)
  const previews = ref<Record<string, SearchPreview>>({})

  let running: AbortController | null = null
  let previewing: AbortController | null = null

  function open(query = '') {
    reset()
    startQuery.value = query
    visible.value = true
    void fetchRecent()
  }

  function close() {
    visible.value = false
    reset()
  }

  /** Nothing found stays in memory once the window is closed. */
  function reset() {
    cancelSearch()
    previewing?.abort()
    response.value = null
    answeredQuery.value = ''
    recent.value = []
    previews.value = {}
  }

  function cancelSearch() {
    running?.abort()
    running = null
    loading.value = false
    error.value = null
  }

  function clearResults() {
    cancelSearch()
    response.value = null
    answeredQuery.value = ''
  }

  async function search(query: string, module: string, kind: string) {
    cancelSearch()
    const request = new AbortController()
    running = request
    loading.value = true
    const department = useDepartmentsStore().activeDepartmentId
    try {
      const { data } = await searchApi.search({ query, module, kind, department }, request.signal)
      if (running !== request) return
      response.value = data
      answeredQuery.value = query
      kinds.value = data.kinds
    } catch (e) {
      if (isCancel(e) || running !== request) return
      response.value = null
      error.value = getApiErrorMessage(e, 'Die Suche ist gerade nicht möglich.')
    } finally {
      if (running === request) loading.value = false
    }
  }

  /** Records with exactly this code; null if the server could not be asked. */
  async function findByCode(code: string): Promise<SearchResult[] | null> {
    try {
      return (await searchApi.byCode(code, useDepartmentsStore().activeDepartmentId)).data.results
    } catch {
      return null
    }
  }

  /** Also tells which kinds of records may be searched at all. */
  async function fetchRecent() {
    try {
      const { data } = await searchApi.recent(readRecentRecords(), useDepartmentsStore().activeDepartmentId)
      if (!visible.value) return
      kinds.value = data.kinds
      recent.value = data.results
    } catch {
      // The window works without the list; a real problem shows up when searching.
    }
  }

  async function fetchPreview(reference: SearchReference) {
    if (previews.value[keyOf(reference)]) return
    previewing?.abort()
    const request = new AbortController()
    previewing = request
    try {
      const { data } = await searchApi.preview(reference, useDepartmentsStore().activeDepartmentId, request.signal)
      if (previewing === request) previews.value[keyOf(reference)] = data
    } catch {
      // Without a preview the row still opens the record.
    }
  }

  function previewOf(reference: SearchReference): SearchPreview | null {
    return previews.value[keyOf(reference)] ?? null
  }

  return {
    visible, startQuery, kinds, response, answeredQuery, recent, loading, error,
    open, close, search, clearResults, findByCode, fetchPreview, previewOf, remember: rememberRecord,
  }
})

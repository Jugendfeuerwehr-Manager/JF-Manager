import { defineStore } from 'pinia'
import { ref } from 'vue'
import { readinessApi } from '@/api/readiness'
import type { BulkCandidates, BulkInput, EvidenceMatrix, EvidenceSubmission, FunctionInput, ReadinessOverview } from '@/types/readiness'
import { classifyApiError, getApiErrorMessage, type ApiErrorKind } from '@/utils/apiError'

/** Demand per function, matrix, recording for several people and checking what people handed in. */
export const useReadinessStore = defineStore('readiness', () => {
  const overview = ref<ReadinessOverview | null>(null)
  const matrix = ref<EvidenceMatrix | null>(null)
  const candidates = ref<BulkCandidates | null>(null)
  const submissions = ref<EvidenceSubmission[]>([])
  const loading = ref(false)
  const loadError = ref<ApiErrorKind | null>(null)
  const busy = ref(false)
  const error = ref<string | null>(null)
  /** Problems per member id after a refused bulk save. */
  const problems = ref<Record<string, string>>({})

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
  const fetchOverview = () => load(async () => { overview.value = (await readinessApi.overview()).data })
  const fetchMatrix = () => load(async () => { matrix.value = (await readinessApi.matrix()).data })
  const fetchCandidates = (type?: number) => load(async () => { candidates.value = (await readinessApi.candidates(type)).data })
  const fetchSubmissions = () => load(async () => { submissions.value = (await readinessApi.submissions()).data.results })

  async function change(request: () => Promise<unknown>, fallback: string) {
    busy.value = true
    error.value = null
    problems.value = {}
    try {
      await request()
      return true
    } catch (err) {
      const errors = (err as { response?: { data?: { errors?: Record<string, string> } } }).response?.data?.errors
      problems.value = errors ?? {}
      error.value = getApiErrorMessage(err, fallback)
      return false
    } finally {
      busy.value = false
    }
  }

  async function saveFunction(data: FunctionInput, id?: number) {
    const saved = await change(() => (id ? readinessApi.updateFunction(id, data) : readinessApi.createFunction(data)), 'Der Bedarf konnte nicht gespeichert werden.')
    if (saved) await fetchOverview()
    return saved
  }
  async function removeFunction(id: number) {
    const removed = await change(() => readinessApi.removeFunction(id), 'Die Funktion konnte nicht gelöscht werden.')
    if (removed) await fetchOverview()
    return removed
  }
  const record = (data: BulkInput) => change(() => readinessApi.record(data), 'Die Nachweise konnten nicht gespeichert werden.')
  async function decide(id: number, data: { accept: boolean; date_acquired?: string; reason?: string }) {
    const done = await change(() => readinessApi.decide(id, data), 'Die Entscheidung konnte nicht gespeichert werden.')
    if (done) submissions.value = submissions.value.filter((row) => row.id !== id)
    return done
  }
  async function submissionFile(id: number): Promise<Blob | null> {
    try {
      return (await readinessApi.submissionFile(id)).data
    } catch {
      error.value = 'Die Datei konnte nicht geladen werden.'
      return null
    }
  }

  return {
    overview, matrix, candidates, submissions, loading, loadError, busy, error, problems,
    fetchOverview, fetchMatrix, fetchCandidates, fetchSubmissions, saveFunction, removeFunction, record, decide, submissionFile,
  }
})

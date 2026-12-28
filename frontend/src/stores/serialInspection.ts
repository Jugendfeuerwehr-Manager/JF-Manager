import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { equipmentApi } from '@/api/equipment'
import { classifyApiError, getApiErrorMessage, type ApiErrorKind } from '@/utils/apiError'
import { answerOpenChecks, failures, serialResult, serialRow, type SerialRow } from '@/utils/serialInspection'

/** One check type for many pieces of the same kind, with measured values per piece. */
export const useSerialInspectionStore = defineStore('serialInspection', () => {
  const rows = ref<SerialRow[]>([])
  const code = ref('')
  const loading = ref(false)
  const loadError = ref<ApiErrorKind | null>(null)
  const saving = ref(false)
  const error = ref<string | null>(null)

  const typeOf = (row: SerialRow) => row.asset.types.find((type) => type.code.toUpperCase() === code.value.toUpperCase())
  const type = computed(() => rows.value.map(typeOf).find(Boolean) ?? null)
  const checklist = computed(() => type.value?.checklist ?? [])
  const resultOf = (row: SerialRow) => serialResult(row, checklist.value)
  const pending = computed(() => rows.value.filter((row) => !row.saved && resultOf(row) !== 'open'))
  const skipped = ref(0)

  async function open(assets: number[], wanted: string) {
    loading.value = true
    loadError.value = null
    error.value = null
    rows.value = []
    try {
      const { data } = await equipmentApi.batchRows(assets)
      const first = data[0]?.types[0]?.code ?? ''
      code.value = data.some((asset) => asset.types.some((t) => t.code.toUpperCase() === wanted.toUpperCase())) ? wanted : first
      rows.value = data.map(serialRow).filter((row) => typeOf(row))
      skipped.value = assets.length - rows.value.length
    } catch (err) {
      loadError.value = classifyApiError(err)
    } finally {
      loading.value = false
    }
  }

  async function save(date: string, block: boolean, only?: SerialRow): Promise<{ passed: number; failed: number } | null> {
    const batch = (only ? [only] : pending.value).filter((row) => !row.saved && resultOf(row) !== 'open')
    if (!batch.length) return null
    saving.value = true
    error.value = null
    try {
      const items = batch.map((row) => ({
        asset: row.asset.id,
        type: typeOf(row)!.id,
        result: resultOf(row) as 'passed' | 'failed',
        notes: [row.notes.trim(), ...failures(row, checklist.value)].filter(Boolean).join('; '),
        values: Object.fromEntries(Object.entries(row.values).filter(([, value]) => value !== '')),
      }))
      const { data } = await equipmentApi.inspectBatch({ date, mark_defect: block, items })
      const count = { passed: 0, failed: 0 }
      for (const answer of data.results) {
        const row = batch.find((entry) => entry.asset.id === answer.asset)
        if (!row) continue
        row.saved = answer.status === 'recorded'
        row.error = answer.error ?? ''
        if (row.saved) count[resultOf(row) as 'passed' | 'failed'] += 1
      }
      return count
    } catch (err) {
      error.value = getApiErrorMessage(err, 'Die Ergebnisse wurden nicht gespeichert.')
      return null
    } finally {
      saving.value = false
    }
  }

  return { rows, code, type, checklist, pending, skipped, loading, loadError, saving, error, open, save, resultOf, answerOpen: () => answerOpenChecks(rows.value, checklist.value) }
})

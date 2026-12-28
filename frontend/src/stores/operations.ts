import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { operationsApi } from '@/api/operations'
import { equipmentApi } from '@/api/equipment'
import type {
  AssetRef, CrewCandidate, DiaryEntry, Operation, OperationLine, OperationListRow, OperationStatistics, ReportAnswers, TotalReport,
} from '@/types/operations'
import { classifyApiError, getApiErrorMessage, type ApiErrorKind } from '@/utils/apiError'
import { downloadBlob } from '@/utils/downloadBlob'

export const useOperationsStore = defineStore('operations', () => {
  const rows = ref<OperationListRow[]>([])
  const loading = ref(false)
  const loadError = ref<ApiErrorKind | null>(null)
  const current = ref<Operation | null>(null)
  const report = ref<TotalReport | null>(null)
  const candidates = ref<CrewCandidate[]>([])
  const vehicleOptions = ref<AssetRef[]>([])
  const statistics = ref<OperationStatistics | null>(null)
  const busy = ref(false)
  const error = ref<string | null>(null)
  /** Changes after closing need a reason; it goes along with every request. */
  const reason = ref('')
  const locked = computed(() => current.value?.status === 'finalized')
  const editable = computed(() => {
    const may = current.value?.may
    return Boolean(may && (locked.value ? may.finalize : may.change))
  })
  const running = computed(() => rows.value.filter((row) => row.status === 'open'))
  let reportQueue: Promise<unknown> = Promise.resolve()

  const withReason = <T extends object>(data: T) => (locked.value ? { ...data, reason: reason.value.trim() } : data)

  async function fetchList(year?: number) {
    loading.value = true
    loadError.value = null
    try {
      rows.value = (await operationsApi.list(year)).data
    } catch (err) {
      loadError.value = classifyApiError(err)
    } finally {
      loading.value = false
    }
  }

  async function open(id: number) {
    loading.value = true
    loadError.value = null
    current.value = null
    report.value = null
    reason.value = ''
    error.value = null
    try {
      const [operation, total] = await Promise.all([operationsApi.get(id), operationsApi.totalReport(id)])
      current.value = operation.data
      report.value = total.data
    } catch (err) {
      loadError.value = classifyApiError(err)
    } finally {
      loading.value = false
    }
    if (editable.value) await fetchChoices()
  }

  async function fetchChoices() {
    const id = current.value?.id
    if (!id) return
    const [people, vehicles] = await Promise.allSettled([operationsApi.crewCandidates(id, true), operationsApi.vehicleOptions(id)])
    candidates.value = people.status === 'fulfilled' ? people.value.data.results : []
    vehicleOptions.value = vehicles.status === 'fulfilled' ? vehicles.value.data : []
  }

  /** Runs a change that answers with the whole operation; `false` leaves the message in `error`. */
  async function change(request: (id: number) => Promise<{ data: Operation }>, fallback = 'Die Änderung konnte nicht gespeichert werden.') {
    const id = current.value?.id
    if (!id) return false
    busy.value = true
    error.value = null
    try {
      current.value = (await request(id)).data
      return true
    } catch (err) {
      error.value = getApiErrorMessage(err, fallback)
      return false
    } finally {
      busy.value = false
    }
  }

  const update = async (data: Partial<Operation>) => {
    const saved = await change((id) => operationsApi.update(id, withReason(data)))
    if (saved) await fetchReport()
    return saved
  }
  const addLine = async (kind: OperationLine, data: Record<string, unknown>) => {
    const saved = await change((id) => operationsApi.addLine(id, kind, withReason(data)))
    if (saved && kind === 'vehicles') await fetchChoices()
    return saved
  }
  const updateLine = (kind: OperationLine, line: number, data: Record<string, unknown>) =>
    change((id) => operationsApi.updateLine(id, kind, line, withReason(data)))
  const removeLine = async (kind: OperationLine, line: number) => {
    const saved = await change((id) => operationsApi.removeLine(id, kind, line, reason.value.trim()))
    if (saved && kind === 'vehicles') await fetchChoices()
    return saved
  }
  const addDiary = (data: Partial<DiaryEntry>) => change((id) => operationsApi.diary(id, withReason(data)))
  const confirmRespiratory = (people: number[]) => change((id) => operationsApi.confirm(id, people))
  const finalize = () => change((id) => operationsApi.finalize(id), 'Der Einsatz konnte nicht abgeschlossen werden.')

  async function addEquipmentByCode(code: string) {
    let asset: number
    try {
      asset = (await equipmentApi.lookup(code)).data.id
    } catch (err) {
      error.value = classifyApiError(err) === 'not_found'
        ? `Kein Gerät mit der Nummer „${code}“ gefunden.`
        : getApiErrorMessage(err, 'Das Gerät konnte nicht gesucht werden.')
      return false
    }
    return addLine('equipment', { asset })
  }

  async function create(data: Partial<Operation>): Promise<number | null> {
    busy.value = true
    error.value = null
    try {
      return (await operationsApi.create(data)).data.id
    } catch (err) {
      error.value = getApiErrorMessage(err, 'Der Einsatz konnte nicht angelegt werden.')
      return null
    } finally {
      busy.value = false
    }
  }

  async function remind(line: number): Promise<number | null> {
    const operation = current.value
    if (!operation) return null
    error.value = null
    try {
      const { reminded } = (await operationsApi.remind(operation.id, line)).data
      const vehicle = operation.vehicles.find((row) => row.id === line)
      if (vehicle) vehicle.may_remind = false
      return reminded
    } catch (err) {
      error.value = getApiErrorMessage(err, 'Die Erinnerung konnte nicht verschickt werden.')
      return null
    }
  }

  async function fetchReport() {
    const id = current.value?.id
    if (!id) return
    try {
      report.value = (await operationsApi.totalReport(id)).data
    } catch (err) {
      error.value = getApiErrorMessage(err, 'Der Gesamtbericht konnte nicht geladen werden.')
    }
  }

  /** Saves one after the other, so that quick taps never overtake each other. */
  function saveReport(data: { kind?: string; answers?: ReportAnswers; text?: string }): Promise<boolean> {
    const next = reportQueue.then(() => sendReport(data))
    reportQueue = next
    return next
  }

  async function sendReport(data: { kind?: string; answers?: ReportAnswers; text?: string }): Promise<boolean> {
    const id = current.value?.id
    if (!id || !report.value) return false
    busy.value = true
    error.value = null
    try {
      const { data: saved } = await operationsApi.saveTotalReport(id, withReason({ ...data, revision: report.value.revision }))
      if (current.value?.id !== id) return true
      report.value = saved
      Object.assign(current.value, { kind: saved.current_kind, report: saved.text })
      return true
    } catch (err) {
      error.value = getApiErrorMessage(err, 'Der Gesamtbericht konnte nicht gespeichert werden.')
      return false
    } finally {
      busy.value = false
    }
  }

  async function exportCosts() {
    const operation = current.value
    if (!operation) return
    error.value = null
    try {
      downloadBlob((await operationsApi.costExport(operation.id)).data, `einsatz-${operation.number || operation.id}-kostenersatz.csv`)
    } catch (err) {
      error.value = getApiErrorMessage(err, 'Die Aufstellung konnte nicht erstellt werden.')
    }
  }

  async function fetchStatistics(year: number, department?: number | null) {
    loading.value = true
    loadError.value = null
    try {
      statistics.value = (await operationsApi.statistics(year, department)).data
    } catch (err) {
      loadError.value = classifyApiError(err)
    } finally {
      loading.value = false
    }
  }

  return {
    rows, running, loading, loadError, current, report, candidates, vehicleOptions, statistics, busy, error, reason, locked, editable,
    fetchList, open, update, addLine, updateLine, removeLine, addDiary, confirmRespiratory, finalize, addEquipmentByCode, create, remind,
    fetchReport, saveReport, exportCosts, fetchStatistics,
  }
})

import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { operationsApi } from '@/api/operations'
import { useAuthStore } from '@/stores/auth'
import type { CrewCandidate, OperationPerson, RespiratoryEntry, VehicleReport, VehicleReportDraft } from '@/types/operations'
import { classifyApiError, getApiErrorMessage, type ApiErrorKind } from '@/utils/apiError'
import { dropDraft, readDraft, writeDraft } from '@/utils/vehicleReportDrafts'

export type VehicleReportState = 'saved' | 'saving' | 'pending' | 'offline' | 'error' | 'conflict'
type Part = keyof VehicleReportDraft
const SAVE_DELAY_MS = 800
const RETRY_MS = 15_000

type LinkedPerson = OperationPerson & { member: number }
const isLinked = (person: OperationPerson): person is LinkedPerson => person.member !== null

function respiratoryOf(person: LinkedPerson): RespiratoryEntry {
  return {
    member: person.member, breathing_apparatus: person.breathing_apparatus, mask: person.mask,
    pressure_start: person.pressure_start, pressure_end: person.pressure_end, respiratory_minutes: person.respiratory_minutes,
  }
}

function draftOf(report: VehicleReport): VehicleReportDraft {
  // Former members cannot be moved any more; the server keeps their entries.
  const people = report.people.filter(isLinked)
  const seated = new Map<number, LinkedPerson>()
  for (const person of people) if (person.seat && !seated.has(person.member)) seated.set(person.member, person)
  return {
    crew: [...seated.values()].map((person) => ({ seat: person.seat, member: person.member })),
    times: {
      departed_at: report.line.departed_at, arrived_at: report.line.arrived_at, left_at: report.line.left_at,
      returned_at: report.line.returned_at, kilometres: report.line.kilometres,
    },
    respiratory: [...people].sort((a, b) => a.id - b.id).filter((person) => person.respiratory).map(respiratoryOf),
    equipment: [...report.equipment],
    problems: report.problems.map((problem) => ({ ...problem })),
    answers: { ...report.answers },
    text: report.text,
  }
}

/** Vehicle report on the tablet: every tap is kept on the device first and sent as soon as there is a connection. */
export const useVehicleReportStore = defineStore('vehicleReport', () => {
  const report = ref<VehicleReport | null>(null)
  const draft = ref<VehicleReportDraft | null>(null)
  const candidates = ref<CrewCandidate[]>([])
  const otherDepartments = ref(false)
  const licence = ref('')
  const loading = ref(false)
  const loadError = ref<ApiErrorKind | null>(null)
  const state = ref<VehicleReportState>('saved')
  const error = ref<string | null>(null)
  const stored = ref(true)
  const reason = ref('')
  const dirty = ref<Part[]>([])
  const names = computed(() => {
    const known = new Map(candidates.value.map((candidate) => [candidate.id, candidate.name]))
    for (const person of report.value?.people ?? []) if (isLinked(person)) known.set(person.member, person.member_name)
    return known
  })
  let operationId = 0
  let lineId = 0
  let timer: ReturnType<typeof setTimeout> | null = null
  let running: Promise<boolean> | null = null
  let changeCount = 0

  const userId = () => useAuthStore().user?.id ?? 0

  function schedule(delay: number) {
    if (timer) clearTimeout(timer)
    timer = setTimeout(() => void save(), delay)
  }

  function accept(next: VehicleReport, keep: Part[]) {
    const mine = draft.value
    const fresh = draftOf(next)
    if (mine) for (const part of keep) Object.assign(fresh, { [part]: mine[part] })
    report.value = next
    draft.value = fresh
    dirty.value = keep
  }

  function persist() {
    if (!report.value || !draft.value) return
    const parts = Object.fromEntries(dirty.value.map((part) => [part, draft.value?.[part]]))
    stored.value = writeDraft(userId(), lineId, { revision: report.value.revision, savedAt: new Date().toISOString(), parts })
  }

  async function open(operation: number, line: number) {
    close()
    operationId = operation
    lineId = line
    report.value = null
    draft.value = null
    loading.value = true
    loadError.value = null
    try {
      const [{ data }] = await Promise.all([operationsApi.vehicleReport(operation, line), fetchCandidates(false)])
      accept(data, [])
      restore()
    } catch (err) {
      loadError.value = classifyApiError(err)
    } finally {
      loading.value = false
    }
  }

  /** Unsent changes from the last visit: resend them, or ask when somebody saved in between. */
  function restore() {
    const kept = readDraft(userId(), lineId)
    if (!kept || !report.value || !draft.value) return
    Object.assign(draft.value, kept.parts)
    // The seat plan may have changed in the meantime: nobody sits on a seat that is gone.
    const seats = new Set(report.value.seats.map((seat) => seat.key))
    draft.value.crew = draft.value.crew.filter((entry) => seats.has(entry.seat))
    dirty.value = Object.keys(kept.parts) as Part[]
    state.value = kept.revision === report.value.revision ? 'pending' : 'conflict'
    if (state.value === 'pending') schedule(0)
  }

  async function fetchCandidates(all: boolean) {
    const { data } = await operationsApi.crewCandidates(operationId, all, lineId)
    candidates.value = data.results
    otherDepartments.value = data.other_departments
    licence.value = data.licence
  }

  function change(patch: Partial<VehicleReportDraft>) {
    if (!draft.value) return
    Object.assign(draft.value, patch)
    dirty.value = [...new Set([...dirty.value, ...(Object.keys(patch) as Part[])])]
    changeCount++
    persist()
    if (state.value === 'conflict') return
    state.value = 'pending'
    schedule(SAVE_DELAY_MS)
  }

  /** Sends the changed parts; true when the server has everything. */
  async function save(): Promise<boolean> {
    if (running) await running
    if (!report.value || !draft.value || state.value === 'conflict') return false
    if (!dirty.value.length) return true
    if (!sendable().length) return false
    if (report.value.operation.locked && !reason.value.trim()) {
      error.value = 'Der Einsatz ist abgeschlossen. Bitte eine Begründung für die Änderung angeben.'
      state.value = 'error'
      return false
    }
    running = send()
    try {
      return await running
    } finally {
      running = null
    }
  }

  /** A started problem without device or text stays on the device until it says something. */
  function sendable(): Part[] {
    const unfinished = draft.value?.problems.some((problem) => !problem.done && problem.asset === null && !problem.text.trim())
    return dirty.value.filter((part) => part !== 'problems' || !unfinished)
  }

  async function send(): Promise<boolean> {
    if (timer) clearTimeout(timer)
    const current = report.value
    const mine = draft.value
    if (!current || !mine) return false
    const line = lineId
    const before = changeCount
    const parts = sendable()
    const patch = Object.fromEntries(parts.map((part) => [part, mine[part]])) as Partial<VehicleReportDraft>
    state.value = 'saving'
    try {
      const { data } = await operationsApi.saveVehicleReport(operationId, line, {
        ...patch, revision: current.revision, ...(reason.value.trim() ? { reason: reason.value.trim() } : {}),
      })
      if (line !== lineId) return true
      error.value = null
      // Tapped on while saving: those parts stay ours and follow with the next request.
      const left = changeCount !== before ? dirty.value : dirty.value.filter((part) => !parts.includes(part))
      accept(data, left)
      if (left.length) {
        persist()
        state.value = 'pending'
        if (sendable().length) schedule(SAVE_DELAY_MS)
        return false
      }
      dropDraft(userId(), line)
      state.value = 'saved'
      return true
    } catch (err) {
      if (line === lineId) fail(err)
      return false
    }
  }

  function fail(err: unknown) {
    const kind = classifyApiError(err)
    if (kind === 'network' || kind === 'server') {
      state.value = 'offline'
      error.value = null
      schedule(RETRY_MS)
      return
    }
    state.value = kind === 'conflict' ? 'conflict' : 'error'
    error.value = getApiErrorMessage(err, 'Der Bericht konnte nicht gespeichert werden.')
  }

  /** After a conflict: keep the changes of this device on top of the current version, or drop them. */
  async function resolveConflict(keepMine: boolean) {
    const kept = keepMine ? dirty.value : []
    try {
      const { data } = await operationsApi.vehicleReport(operationId, lineId)
      accept(data, kept)
    } catch (err) {
      error.value = getApiErrorMessage(err, 'Der aktuelle Stand konnte nicht geladen werden.')
      return
    }
    error.value = null
    if (!kept.length) {
      dropDraft(userId(), lineId)
      state.value = 'saved'
      return
    }
    persist()
    state.value = 'pending'
    await save()
  }

  async function submit(): Promise<boolean> {
    if (!(await save()) || !report.value) return false
    try {
      const { data } = await operationsApi.submitVehicleReport(operationId, lineId, reason.value.trim())
      Object.assign(report.value, data)
      for (const problem of draft.value?.problems ?? []) problem.done = true
      dropDraft(userId(), lineId)
      error.value = null
      state.value = 'saved'
      return true
    } catch (err) {
      const kind = classifyApiError(err)
      error.value = kind === 'network'
        ? 'Kein Netz. Der Bericht ist gespeichert, aber noch nicht abgesendet.'
        : getApiErrorMessage(err, 'Der Bericht konnte nicht abgesendet werden.')
      return false
    }
  }

  function close() {
    if (timer) clearTimeout(timer)
    timer = null
    dirty.value = []
    state.value = 'saved'
    error.value = null
    reason.value = ''
    lineId = 0
  }

  return {
    report, draft, candidates, otherDepartments, licence, loading, loadError, state, error, stored, reason, names,
    open, fetchCandidates, change, save, resolveConflict, submit,
  }
})

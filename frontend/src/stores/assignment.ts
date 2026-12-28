import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { participationApi, type AssignmentBoard, type BoardApplicant, type DraftTarget } from '@/api/participation'
import { getApiErrorMessage } from '@/utils/apiError'

export const ASSIGNMENT_STALE = 'Die Zuteilung wurde inzwischen von jemand anderem geändert.'

/** The draft saves itself shortly after the last change; applicants only see what is published. */
export const AUTOSAVE_DELAY_MS = 600

export type SortKey = 'applied' | 'name' | 'fairness'

interface ErrorBody { code?: string, detail?: string, reasons?: string[], current?: AssignmentBoard }
const responseOf = (err: unknown) => (err as { response?: { status?: number, data?: ErrorBody } }).response

/** Can `person` take `target` in `draft`? Returns a reason when not (shown while dragging). */
export function blockReason(board: AssignmentBoard, draft: Record<string, DraftTarget>, person: BoardApplicant, target: DraftTarget): string | null {
  const taken = Object.entries(draft).filter(([id, value]) => value === target && Number(id) !== person.member_id).length
  if (target === 'extra') {
    if (!person.general_ok) return person.general_reasons.join('; ') || 'Allgemeine Voraussetzungen nicht erfüllt'
    if (taken >= (board.extra_places ?? 0)) return 'Keine Plätze ohne Position frei'
    return null
  }
  const slot = board.slots.find(s => s.id === target)
  if (!slot) return 'Unbekannte Position'
  if (!person.fits.includes(target)) return (person.reasons[String(target)] ?? []).join('; ') || 'Passt nicht zu dieser Position'
  if (taken >= slot.max) return 'Alle Plätze dieser Position sind belegt'
  return null
}

export const useAssignmentStore = defineStore('assignment', () => {
  const sessionId = ref<number | null>(null)
  const board = ref<AssignmentBoard | null>(null)
  const draft = ref<Record<string, DraftTarget>>({})
  const loading = ref(false)
  const saving = ref(false)
  const error = ref<string | null>(null)
  const reasons = ref<string[]>([])
  const conflict = ref<AssignmentBoard | null>(null)
  const notice = ref<string | null>(null)
  const sort = ref<SortKey>('applied')
  const onlyFor = ref<number | 'all'>('all')

  const dirty = computed(() => !!board.value && JSON.stringify(sorted(draft.value)) !== JSON.stringify(sorted(board.value.draft)))
  /** Draft differs from what the applicants were told. */
  const unpublished = computed(() => {
    if (!board.value) return false
    const published: Record<string, DraftTarget> = {}
    for (const a of board.value.applicants) if (a.published !== null) published[a.member_id] = a.published
    return JSON.stringify(sorted(draft.value)) !== JSON.stringify(sorted(published))
  })

  function sorted(map: Record<string, DraftTarget>) {
    return Object.keys(map).sort().map(key => [key, map[key]])
  }

  /** Everybody without a place, in the chosen order. */
  const waiting = computed(() => {
    const list = (board.value?.applicants ?? []).filter(a => draft.value[a.member_id] === undefined)
    const byName = (a: BoardApplicant, b: BoardApplicant) => `${a.lastname} ${a.name}`.localeCompare(`${b.lastname} ${b.name}`, 'de')
    return [...list].sort((a, b) => {
      if (sort.value === 'name') return byName(a, b)
      if (sort.value === 'fairness') return a.recent_assignments - b.recent_assignments || byName(a, b)
      return a.applied_at.localeCompare(b.applied_at)
    })
  })
  const unassigned = computed(() => (onlyFor.value === 'all' ? waiting.value : waiting.value.filter(a => a.fits.includes(onlyFor.value as number))))

  function inTarget(target: DraftTarget) {
    return (board.value?.applicants ?? []).filter(a => draft.value[a.member_id] === target)
  }

  function adopt(next: AssignmentBoard, keepDraft = false) {
    board.value = next
    if (!keepDraft) draft.value = { ...next.draft }
  }

  const fingerprint = () => JSON.stringify(sorted(draft.value))
  let saveTimer: ReturnType<typeof setTimeout> | null = null
  let running: Promise<boolean> | null = null

  function cancelTimer() {
    if (saveTimer) clearTimeout(saveTimer)
    saveTimer = null
  }

  function scheduleSave() {
    cancelTimer()
    // Two versions exist: first the person decides which one counts.
    if (conflict.value) return
    saveTimer = setTimeout(() => { saveTimer = null; void save() }, AUTOSAVE_DELAY_MS)
  }

  /** Before leaving the page: do not wait for the delay. */
  async function flush(): Promise<void> {
    cancelTimer()
    if (dirty.value && !conflict.value) await save()
  }

  async function load(id: number) {
    if (sessionId.value !== id) { cancelTimer(); board.value = null; draft.value = {}; conflict.value = null }
    sessionId.value = id
    loading.value = true
    error.value = null
    try {
      adopt((await participationApi.assignment(id)).data)
    } catch (err) {
      error.value = getApiErrorMessage(err, 'Die Zuteilung konnte nicht geladen werden.')
    } finally {
      loading.value = false
    }
  }

  /** Assign `memberId` to `target` (or back to the applications with null). */
  function assign(memberId: number, target: DraftTarget | null): string | null {
    if (!board.value) return null
    const person = board.value.applicants.find(a => a.member_id === memberId)
    if (!person) return null
    if (target === null) {
      const next = { ...draft.value }
      delete next[memberId]
      draft.value = next
      scheduleSave()
      notice.value = `${person.name} ${person.lastname} zurück zu den Bewerbungen.`
      return null
    }
    const reason = blockReason(board.value, draft.value, person, target)
    if (reason) { notice.value = reason; return reason }
    draft.value = { ...draft.value, [memberId]: target }
    scheduleSave()
    const label = target === 'extra' ? 'ohne Position' : board.value.slots.find(s => s.id === target)?.label
    notice.value = `${person.name} ${person.lastname} zugeteilt: ${label}.`
    return null
  }

  function handleError(err: unknown, fallback: string) {
    const response = responseOf(err)
    if (response?.status === 409) {
      conflict.value = response.data?.current ?? null
      error.value = ASSIGNMENT_STALE
      return
    }
    reasons.value = response?.data?.reasons ?? []
    error.value = getApiErrorMessage(err, fallback)
  }

  async function send(id: number, revision: number): Promise<boolean> {
    const sent = fingerprint()
    saving.value = true
    error.value = null
    reasons.value = []
    try {
      const next = (await participationApi.saveAssignment(id, { revision, draft: draft.value })).data
      if (sessionId.value !== id) return true
      // Changes made while the request was running stay and are saved next.
      const changed = fingerprint() !== sent
      adopt(next, changed)
      if (changed) scheduleSave()
      return true
    } catch (err) {
      if (sessionId.value === id) handleError(err, 'Der Entwurf konnte nicht gespeichert werden.')
      return false
    } finally {
      saving.value = false
    }
  }

  /** Saves one after the other: each request needs the revision of the one before. */
  async function save(): Promise<boolean> {
    while (running) await running
    if (!board.value || sessionId.value === null) return false
    if (!dirty.value) return true
    running = send(sessionId.value, board.value.revision)
    try {
      return await running
    } finally {
      running = null
    }
  }

  async function publish(keepOpen: boolean): Promise<boolean> {
    if (!board.value || sessionId.value === null) return false
    cancelTimer()
    if (!(await save())) return false
    cancelTimer()
    saving.value = true
    error.value = null
    try {
      adopt((await participationApi.publishAssignment(sessionId.value, { revision: board.value!.revision, keep_open: keepOpen })).data)
      notice.value = 'Zuteilung veröffentlicht. Alle Bewerbenden werden benachrichtigt.'
      return true
    } catch (err) {
      handleError(err, 'Die Zuteilung konnte nicht veröffentlicht werden.')
      return false
    } finally {
      saving.value = false
    }
  }

  function useServerVersion() {
    if (conflict.value) adopt(conflict.value)
    conflict.value = null
    error.value = null
  }

  function keepDraftOnServerVersion() {
    if (conflict.value) adopt(conflict.value, true)
    conflict.value = null
    error.value = null
    if (dirty.value) scheduleSave()
  }

  return {
    sessionId, board, draft, loading, saving, error, reasons, conflict, notice, sort, onlyFor, dirty, unpublished, waiting, unassigned,
    inTarget, load, assign, save, flush, publish, useServerVersion, keepDraftOnServerVersion,
  }
})

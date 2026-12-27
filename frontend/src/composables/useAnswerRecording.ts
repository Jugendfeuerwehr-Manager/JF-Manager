/**
 * Records an answer for members or staff and remembers how to correct it. "Rückgängig" is only
 * offered where the earlier state comes back exactly; a registration is never deleted, so an
 * unanswered person can only be given the opposite answer.
 */
import { ref } from 'vue'
import type { ReasonCategory, RegistrationRow } from '@/api/participation'
import { memberRows, staffRows, type Answer, type AnswerRow } from '@/components/participation/answerRows'
import { useParticipationStore } from '@/stores/participation'
import { useStaffResponsesStore } from '@/stores/staffResponses'
import type { StaffResponsePerson } from '@/types/duties'

export type AnswerKind = 'members' | 'staff'

export interface Correction { label: string, run: () => Promise<void> }
export interface Recorded {
  kind: AnswerKind
  id: number
  text: string
  /** Refusals can be given a reason afterwards. */
  asksReason: boolean
  correction: Correction | null
}

interface Input { answer: Answer, reason: ReasonCategory, note: string, slot?: number | null }

export function useAnswerRecording() {
  const store = useParticipationStore()
  const staffStore = useStaffResponsesStore()
  const recorded = ref<Recorded | null>(null)
  const problem = ref<string | null>(null)

  const assignment = () => store.registrations?.mode === 'assignment'
  const findMember = (id: number) => store.registrations?.members.find(row => row.member_id === id)
  const findStaff = (id: number) => staffStore.data?.people.find(person => person.user_id === id)

  async function send(kind: AnswerKind, id: number, input: Input): Promise<string | null> {
    const reason = { category: input.reason, note: input.note }
    if (kind === 'staff') {
      const person = findStaff(id)
      return person ? staffStore.record(person, input.answer, reason) : null
    }
    const yes = assignment() ? 'applied' : 'registered'
    const target = input.answer === 'yes' ? yes : 'cancelled'
    const result = await store.setRegistration(id, target, reason, input.slot === undefined ? {} : { slot: input.slot })
    return result.ok ? null : result.message ?? 'Die Rückmeldung konnte nicht erfasst werden.'
  }

  /** What was recorded, read back from the server's answer (e.g. the waiting list instead of a place). */
  function describe(kind: AnswerKind, id: number): AnswerRow | undefined {
    if (kind === 'staff') return staffStore.data ? staffRows(staffStore.data).find(row => row.id === id) : undefined
    return store.registrations ? memberRows(store.registrations).find(row => row.id === id) : undefined
  }

  function memberCorrection(before: RegistrationRow, answer: Answer): Omit<Correction, 'run'> & { input: Input } {
    const { state, registration } = before
    const none = { reason: '' as ReasonCategory, note: '' }
    if (answer === 'yes') {
      if (state === 'cancelled' && registration) {
        return { label: 'Rückgängig', input: { answer: 'no', reason: registration.reason_category, note: registration.reason_note ?? '' } }
      }
      return { label: assignment() ? 'Doch zurückziehen' : 'Doch abmelden', input: { answer: 'no', ...none } }
    }
    if (state === 'registered') return { label: 'Rückgängig', input: { answer: 'yes', ...none, slot: registration?.slot ?? undefined } }
    const again = assignment() ? 'Doch bewerben' : store.registrations?.mode === 'opt_out' ? 'Doch zusagen' : 'Doch anmelden'
    // A new application or registration joins at the end of the line.
    return { label: again, input: { answer: 'yes', ...none, slot: registration?.preferred_slot ?? undefined } }
  }

  function staffCorrection(before: StaffResponsePerson, answer: Answer): Omit<Correction, 'run'> & { input: Input } {
    if (before.state === 'open') {
      return { label: answer === 'yes' ? 'Doch absagen' : 'Doch zusagen', input: { answer: answer === 'yes' ? 'no' : 'yes', reason: '', note: '' } }
    }
    return { label: 'Rückgängig', input: { answer: before.state, reason: before.reason_category, note: before.reason_note ?? '' } }
  }

  async function record(kind: AnswerKind, row: AnswerRow, input: Input, correcting = false): Promise<void> {
    const member = kind === 'members' ? findMember(row.id) : undefined
    const person = kind === 'staff' ? findStaff(row.id) : undefined
    const correction = member ? memberCorrection(member, input.answer) : person ? staffCorrection(person, input.answer) : null
    // Only the reason of an existing refusal changed.
    const sameAnswer = input.answer === 'no' && (member?.state === 'cancelled' || person?.state === 'no')
    problem.value = null
    const message = await send(kind, row.id, input)
    if (message) {
      problem.value = `${row.name}: ${message}`
      recorded.value = null
      return
    }
    const after = describe(kind, row.id)
    if (sameAnswer) {
      recorded.value = { kind, id: row.id, text: `${row.name}: Grund gespeichert`, asksReason: false, correction: null }
      return
    }
    recorded.value = {
      kind,
      id: row.id,
      text: `${row.name}: ${after?.badge.label ?? 'erfasst'}`,
      asksReason: input.answer === 'no' && !input.reason && !correcting,
      correction: correction && !correcting
        ? { label: correction.label, run: () => record(kind, row, correction.input, true) }
        : null,
    }
  }

  function clear() {
    recorded.value = null
    problem.value = null
  }

  return { recorded, problem, record, clear }
}

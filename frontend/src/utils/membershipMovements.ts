/**
 * What saving the member form logs in the membership history and how it counts in the
 * DJF annual report. Mirrors `membership.services.lifecycle` (record_join_date, sync_exit,
 * record_stage_change, record_department_changes) so the form can say it before saving.
 */
import {
  EXIT_KIND_LABELS,
  EXIT_REASON_LABELS,
  JOIN_KIND_LABELS,
  type ExitKind,
  type ExitReason,
  type JoinKind
} from '@/types/membership'

export interface MovementFormState {
  /** ISO dates (YYYY-MM-DD) */
  joined: string | null
  left_at: string | null
  status: number | null
  departments: number[]
  /** null: no join logged yet (older data); the report counts the join date as "neu" */
  join_kind: JoinKind | null
  /** null: no exit logged yet (older data) or nothing chosen */
  exit_kind: ExitKind | null
  exit_reason: ExitReason | ''
}

export interface PlannedMovement {
  tone: 'join' | 'exit' | 'stage' | 'undo'
  text: string
  /** Where it counts, e.g. "Jahresmeldung 2026: Zugang neu"; null if it counts nowhere. */
  report: string | null
  /** Something to complete for a plausible report. */
  warning?: string
}

export interface MovementNames {
  status: (id: number | null) => string
  department: (id: number) => string
  /** Whether the department is an Einsatzabteilung */
  isOperational: (id: number) => boolean
  /** Whether the department is neither youth nor Einsatzabteilung, e.g. a marching band */
  isOther: (id: number) => boolean
  /** ISO date of today, the date of stage changes and department moves */
  today: string
}

const germanDate = (iso: string) => iso.split('-').reverse().join('.')
const reportYear = (iso: string) => `Jahresmeldung ${iso.slice(0, 4)}`

function departmentSuffix(ids: number[], names: MovementNames): string {
  if (!ids.length) return ''
  return ` (${ids.map(names.department).join(', ')})`
}

function joinMovements(before: MovementFormState | null, after: MovementFormState, names: MovementNames): PlannedMovement[] {
  const previous = before?.joined ?? null
  const kindChosen = after.join_kind !== null
  if (previous === after.joined && (!kindChosen || after.join_kind === before?.join_kind)) return []
  if (!after.joined) {
    if (!previous || before?.join_kind === null) return []
    return [{ tone: 'undo', text: `Zugang vom ${germanDate(previous)} wird entfernt`, report: `${reportYear(previous)}: zählt nicht mehr` }]
  }
  const kind = after.join_kind ?? 'joined_new'
  const label = JOIN_KIND_LABELS[kind]
  const moved = before?.join_kind && previous && previous !== after.joined ? ` (bisher ${germanDate(previous)})` : ''
  return [
    {
      tone: 'join',
      text: `${label} am ${germanDate(after.joined)}${moved}${departmentSuffix(after.departments, names)}`,
      report: `${reportYear(after.joined)}: ${label}`
    }
  ]
}

function exitMovements(before: MovementFormState | null, after: MovementFormState): PlannedMovement[] {
  const previous = before?.left_at ?? null
  if (previous === after.left_at && after.exit_kind === null && !after.exit_reason) return []
  if (!after.left_at) {
    if (!previous) return []
    return [{ tone: 'undo', text: `Austritt vom ${germanDate(previous)} wird zurückgenommen`, report: `${reportYear(previous)}: Abgang entfällt` }]
  }
  const kind = after.exit_kind ?? 'exit_other'
  const reason = kind === 'exit_other' ? after.exit_reason : ''
  const unchanged =
    previous === after.left_at && before?.exit_kind === kind && (before?.exit_reason ?? '') === reason
  if (unchanged) return []
  const reasonText = reason ? `, Grund: ${EXIT_REASON_LABELS[reason]}` : ''
  return [
    {
      tone: 'exit',
      text: `${EXIT_KIND_LABELS[kind]} am ${germanDate(after.left_at)}${reasonText}`,
      report: `${reportYear(after.left_at)}: ${kind === 'exit_ea' ? 'Abgang in die Einsatzabteilung' : 'Abgang sonstige'}`,
      warning: kind === 'exit_other' && !reason ? 'Ohne Grund ist die Jahresmeldung nicht plausibel.' : undefined
    }
  ]
}

function departmentMovements(before: MovementFormState, after: MovementFormState, names: MovementNames): PlannedMovement[] {
  const added = after.departments.filter((id) => !before.departments.includes(id))
  const removed = before.departments.filter((id) => !after.departments.includes(id))
  // A former member no longer moves: the leave counts in the departments it was logged for.
  if (after.left_at && after.left_at <= names.today) return []
  const isYouth = (id: number) => !names.isOperational(id) && !names.isOther(id)
  const toOperational = after.departments.some(names.isOperational) && !after.departments.some(isYouth)
  return [
    ...added.map((id) => ({
      tone: 'join' as const,
      text: `Wechsel in ${names.department(id)} am ${germanDate(names.today)}`,
      report: `${reportYear(names.today)} ${names.department(id)}: Zugang andere Organisation`
    })),
    ...removed.map((id) => {
      const isTransferToOperational = toOperational && isYouth(id)
      return {
        tone: 'exit' as const,
        text: `Wechsel aus ${names.department(id)} am ${germanDate(names.today)}`,
        report: `${reportYear(names.today)} ${names.department(id)}: ${isTransferToOperational ? 'Abgang in die Einsatzabteilung' : 'Abgang sonstige'}`,
        warning: isTransferToOperational ? undefined : 'Grund danach im Mitgliedschaftsverlauf ergänzen.'
      }
    })
  ]
}

function stageMovements(before: MovementFormState, after: MovementFormState, names: MovementNames): PlannedMovement[] {
  if (before.status === after.status) return []
  return [
    {
      tone: 'stage',
      text: `Stufe ${names.status(before.status)} → ${names.status(after.status)} am ${germanDate(names.today)}`,
      report: null
    }
  ]
}

/** The movements saving would log; ``before`` is null for a new member. */
export function plannedMovements(
  before: MovementFormState | null,
  after: MovementFormState,
  names: MovementNames
): PlannedMovement[] {
  if (before === null) return [...joinMovements(null, after, names), ...exitMovements(null, after)]
  return [
    ...stageMovements(before, after, names),
    ...departmentMovements(before, after, names),
    ...joinMovements(before, after, names),
    ...exitMovements(before, after)
  ]
}

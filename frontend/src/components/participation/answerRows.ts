/** Members and staff brought into one shape, so both groups share one list (AnswerList). */
import type { ReasonCategory, RegistrationOverview, RegistrationRow, SlotConfig } from '@/api/participation'
import type { StaffResponses } from '@/types/duties'
import { dutyStateMeta } from '@/utils/duties'
import { stateLabel, type StateLabel } from './registrationLabels'

export type AnswerGroup = 'open' | 'waiting' | 'in' | 'out' | 'unfit' | 'other'
export type Answer = 'yes' | 'no'

export interface AnswerRow {
  id: number
  name: string
  group: AnswerGroup
  badge: StateLabel
  hints: string[]
  warnings: string[]
  reason: ReasonCategory
  note: string | null
  /** Counted by "Um Rückmeldung bitten": no answer yet, although the person could give one. */
  askable: boolean
  /** What recording this answer is called, e.g. "Anmelden"; null where it is not possible. */
  yes: string | null
  no: string | null
}

export interface AnswerSection { group: AnswerGroup, title: string, rows: AnswerRow[] }

const byName = (a: { sort: string }, b: { sort: string }) => a.sort.localeCompare(b.sort, 'de')

function groupOf(row: RegistrationRow): AnswerGroup {
  if (row.asked_as_staff && !row.registration) return 'other'
  switch (row.state) {
    case 'registered': case 'assigned': return 'in'
    case 'waitlisted': case 'applied': return 'waiting'
    case 'cancelled': case 'not_selected': return 'out'
    case 'no_response': return row.eligibility.ok ? 'open' : 'unfit'
    default: return 'open'
  }
}

function positionText(row: RegistrationRow, slots: SlotConfig[]): string | null {
  if (!slots.length || !row.registration) return null
  const label = (id: number | null) => slots.find(slot => slot.id === id)?.label
  if (row.state === 'registered' || row.state === 'assigned') return label(row.registration.slot) ?? 'ohne Position'
  if (row.state === 'applied') return `Wunsch: ${label(row.registration.preferred_slot) ?? 'beliebige passende Position'}`
  if (row.state === 'waitlisted') return `Wartet auf: ${label(row.registration.preferred_slot) ?? 'beliebige Position'}`
  return null
}

function yesLabel(row: RegistrationRow, overview: RegistrationOverview): string | null {
  // The server refuses people outside the target group and without the requirements.
  if (!row.in_target || !row.eligibility.ok) return null
  if (overview.mode === 'assignment') return row.state === 'no_response' || row.state === 'cancelled' ? 'Bewerbung erfassen' : null
  if (row.state === 'waitlisted') return overview.counts.free === 0 ? null : 'Freien Platz geben'
  if (row.state === 'registered') return null
  return overview.mode === 'opt_out' ? 'Zusagen' : 'Anmelden'
}

function noLabel(row: RegistrationRow): string | null {
  if (!row.in_target || row.state === 'cancelled' || row.state === 'not_selected') return null
  return row.state === 'applied' ? 'Bewerbung zurückziehen' : 'Abmelden'
}

function memberRow(row: RegistrationRow, overview: RegistrationOverview): AnswerRow {
  const group = groupOf(row)
  const { registration } = row
  const warnings: string[] = []
  if (registration?.conflict) warnings.push(`Voraussetzung nicht mehr erfüllt: ${registration.conflict_reasons.join('; ')}`)
  else if (!row.eligibility.ok) warnings.push(`Voraussetzungen nicht erfüllt: ${row.eligibility.reasons.join('; ')}`)
  const badge = stateLabel(row.state, row.waitlist_position)
  return {
    id: row.member_id,
    name: `${row.name} ${row.lastname}`,
    group,
    badge: group === 'other' ? { label: 'Als Betreuer/in gefragt', severity: 'neutral', icon: 'pi pi-user' }
      : group === 'unfit' ? { label: 'Nicht möglich', severity: 'neutral', icon: 'pi pi-ban' } : badge,
    hints: [
      positionText(row, overview.slots ?? []),
      registration?.late ? 'nach Frist erfasst' : null,
      registration?.source === 'staff' ? 'durch Betreuende erfasst' : null,
      row.in_target ? null : 'nicht mehr in der Zielgruppe',
    ].filter((hint): hint is string => !!hint),
    warnings,
    askable: group === 'open' && row.eligibility.ok,
    reason: registration?.reason_category ?? '',
    note: registration?.reason_note ?? null,
    yes: group === 'other' ? null : yesLabel(row, overview),
    no: group === 'other' || group === 'unfit' ? null : noLabel(row),
  }
}

/** People outside the target group only matter while they still hold a registration. */
export function memberRows(overview: RegistrationOverview): AnswerRow[] {
  const visible = overview.members.filter(row => row.in_target || row.registration)
  const waiting = (row: RegistrationRow) => row.waitlist_position ?? 0
  return visible
    .map(row => ({ row, sort: `${row.lastname} ${row.name}` }))
    .sort((a, b) => waiting(a.row) - waiting(b.row) || byName(a, b))
    .map(({ row }) => memberRow(row, overview))
}

export function staffRows(data: StaffResponses): AnswerRow[] {
  return data.people
    .map(person => ({ person, sort: person.name }))
    .sort(byName)
    .map(({ person }) => ({
      id: person.user_id,
      name: person.name,
      group: person.state === 'yes' ? 'in' : person.state === 'no' ? 'out' : 'open',
      badge: dutyStateMeta(person.state),
      hints: [person.late ? 'nach Frist' : '', person.source === 'staff' ? 'von anderen erfasst' : ''].filter(Boolean),
      warnings: [],
      askable: person.state === 'open',
      reason: person.reason_category,
      note: person.reason_note,
      yes: person.state === 'yes' ? null : 'Zusagen',
      no: person.state === 'no' ? null : 'Absagen',
    }))
}

export type SectionTitles = Record<AnswerGroup, string>

export function sectionTitles(kind: 'members' | 'staff', mode: RegistrationOverview['mode'] | null): SectionTitles {
  const other = 'Als Betreuer/in gefragt'
  const unfit = 'Voraussetzungen nicht erfüllt'
  if (kind === 'staff') return { open: 'Ohne Antwort', waiting: 'Wartend', in: 'Zugesagt', out: 'Abgesagt', unfit, other }
  if (mode === 'opt_out') return { open: 'Ohne Rückmeldung, eingeplant', waiting: 'Warteliste', in: 'Zugesagt', out: 'Abgemeldet', unfit, other }
  if (mode === 'assignment') return { open: 'Ohne Antwort', waiting: 'Beworben', in: 'Zugeteilt', out: 'Abgemeldet', unfit, other }
  return { open: 'Ohne Antwort', waiting: 'Warteliste', in: 'Angemeldet', out: 'Abgemeldet', unfit, other }
}

const ORDER: AnswerGroup[] = ['open', 'waiting', 'in', 'out', 'unfit', 'other']

export function sectionsOf(rows: AnswerRow[], titles: SectionTitles): AnswerSection[] {
  return ORDER
    .map(group => ({ group, title: titles[group], rows: rows.filter(row => row.group === group) }))
    .filter(section => section.rows.length > 0)
}

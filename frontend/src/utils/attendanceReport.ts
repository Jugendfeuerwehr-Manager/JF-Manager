/** Pure helpers shared by the attendance evaluation on screen and its PDF. */
import type {
  AttendanceReport,
  AttendanceReportGroup,
  AttendanceReportPerson,
  AttendanceReportService,
  AttendanceWarning,
} from '@/types/servicebook'

/** Whom an evaluation is about: both, or only one of the two. */
export type ReportPeople = 'both' | 'members' | 'staff'
export type ReportGroupKey = 'members' | 'staff'
export type EntryState = 'A' | 'E' | 'F'

export const ENTRY_LABELS: Record<EntryState, string> = { A: 'anwesend', E: 'entschuldigt', F: 'gefehlt' }
export const HIDDEN_SERVICE = 'Interner Dienst'

const DAY = new Intl.DateTimeFormat('de-DE', { weekday: 'short' })

export function formatNumber(value: number): string {
  return value.toLocaleString('de-DE', { maximumFractionDigits: 1 })
}

export function serviceTopic(service: AttendanceReportService): string {
  return service.topic || 'Ohne Thema'
}

/** "Mo, 02.03.2026" */
export function serviceDay(service: AttendanceReportService): string {
  const date = service.start.slice(0, 10)
  const weekday = DAY.format(new Date(`${date}T12:00:00`)).replace('.', '')
  return `${weekday}, ${date.slice(8)}.${date.slice(5, 7)}.${date.slice(0, 4)}`
}

/** What somebody has recorded for the service at this position. */
export function entryState(person: AttendanceReportPerson, index: number): EntryState | null {
  const state = person.entries[index]
  return state === 'A' || state === 'E' || state === 'F' ? state : null
}

/** The part that leads the evaluation, and the team below it if both are shown. */
export function reportParts(people: ReportPeople): { main: ReportGroupKey; second: ReportGroupKey | null } {
  if (people === 'staff') return { main: 'staff', second: null }
  return { main: 'members', second: people === 'both' ? 'staff' : null }
}

/** The previous year, or nothing when there was not a single entry to compare with. */
export function comparable(previous: AttendanceReport | null, key: ReportGroupKey): AttendanceReportGroup | null {
  return previous?.[key].summary.recorded ? previous[key] : null
}

/** "3 mehr als im Vorjahr"; `units` are singular and plural. */
export function comparison(now: number, before: number, units?: [string, string]): string {
  const delta = Math.round((now - before) * 10) / 10
  if (!delta) return 'wie im Vorjahr'
  const amount = Math.abs(delta)
  const unit = units ? ` ${amount === 1 ? units[0] : units[1]}` : ''
  return `${formatNumber(amount)}${unit} ${delta > 0 ? 'mehr' : 'weniger'} als im Vorjahr`
}

/** Both rates are rounded first, so that the difference fits the numbers shown. */
export function compareRates(now: number | null, before: number | null): string {
  if (now === null || before === null) return ''
  return comparison(Math.round(now), Math.round(before), ['Punkt', 'Punkte'])
}

export function trendText(person: AttendanceReportPerson): string {
  const delta = person.trend?.delta ?? 0
  if (Math.abs(delta) < 10) return 'gleichbleibend'
  const points = Math.round(Math.abs(delta))
  return delta < 0 ? `${points} Punkte weniger` : `${points} Punkte mehr`
}

export function warningLabel(warning: AttendanceWarning, person: AttendanceReportPerson): string {
  if (warning === 'low_rate') return 'Geringe Teilnahme'
  if (warning === 'declining') return 'Deutlicher Rückgang'
  return `${person.missed_in_a_row}× in Folge gefehlt`
}

/** How many services took place somewhere, with their hours; the key is the place as shown. */
export function servicesPerPlace(services: AttendanceReportService[]): Map<string, { count: number; hours: number }> {
  const places = new Map<string, { count: number; hours: number }>()
  for (const { place, hours } of services) {
    const entry = places.get(place) ?? { count: 0, hours: 0 }
    places.set(place, { count: entry.count + 1, hours: entry.hours + hours })
  }
  return places
}

export interface MatrixDepartment {
  id: number | null
  /** Positions in `services.items` that belong to this department. */
  columns: number[]
  members: AttendanceReportPerson[]
  staff: AttendanceReportPerson[]
}

/** One matrix per department: people of one department never have entries in the columns of another. */
export function matrixDepartments(report: AttendanceReport, people: ReportPeople): MatrixDepartment[] {
  const columns = new Map<number | null, number[]>()
  report.services.items.forEach((service, index) => {
    columns.set(service.department, [...(columns.get(service.department) ?? []), index])
  })
  const present = (group: AttendanceReportGroup, positions: number[]) =>
    group.people.filter((person) => positions.some((index) => entryState(person, index)))
  return [...columns]
    .map(([id, positions]) => ({
      id,
      columns: positions,
      members: people === 'staff' ? [] : present(report.members, positions),
      staff: people === 'members' ? [] : present(report.staff, positions),
    }))
    .filter((matrix) => matrix.members.length || matrix.staff.length)
}

/** Builds an evaluation from entries, the way the backend answers; all people are fictitious. */
import type {
  AttendanceBreakdown,
  AttendanceCounts,
  AttendanceReport,
  AttendanceReportGroup,
  AttendanceReportPerson,
  AttendanceReportService,
} from '@/types/servicebook'

const KEYS = { A: 'present', E: 'excused', F: 'absent' } as const

function count(entries: string): AttendanceCounts & { rate: number | null } {
  const counts = { present: 0, excused: 0, absent: 0, recorded: 0 }
  for (const state of entries) {
    if (!(state in KEYS)) continue
    counts[KEYS[state as keyof typeof KEYS]] += 1
    counts.recorded += 1
  }
  return { ...counts, rate: counts.recorded ? Math.round((1000 * counts.present) / counts.recorded) / 10 : null }
}

export function reportService(id: number, start: string, extra: Partial<AttendanceReportService> = {}): AttendanceReportService {
  return { id, start: `${start}T18:00:00+01:00`, hours: 2, topic: 'Funk', place: 'Gerätehaus', department: 1, restricted: false, ...extra }
}

export function reportPerson(id: number, list_name: string, entries: string, extra: Partial<AttendanceReportPerson> = {}): AttendanceReportPerson {
  const counts = count(entries)
  return {
    id, list_name, full_name: list_name.split(', ').reverse().join(' '), entries, ...counts,
    groups: [], hours: counts.present * 2, months: [], trend: null, missed_in_a_row: 0, warnings: [], ...extra,
  }
}

function reportGroup(people: AttendanceReportPerson[], items: AttendanceReportService[], withGroups: boolean): AttendanceReportGroup {
  const at = (wanted: (service: AttendanceReportService) => boolean, of = people) =>
    count(of.map((person) => items.map((service, index) => (wanted(service) ? person.entries[index] : '-')).join('')).join(''))
  const breakdown = (names: string[], entries: (name: string) => ReturnType<typeof count>): AttendanceBreakdown[] =>
    [...new Set(names)].map((name) => ({ id: name || null, name, ...entries(name) })).filter((row) => row.recorded)
  return {
    summary: {
      ...at(() => true),
      hours: people.reduce((sum, person) => sum + person.hours, 0),
      people: people.length,
      with_warnings: people.filter((person) => person.warnings.length).length,
    },
    months: [...new Set(items.map((service) => service.start.slice(0, 7)))].map((month) => ({ month, ...at((service) => service.start.startsWith(month)) })),
    services: items.map((service) => at((other) => other === service)),
    places: breakdown(items.map((service) => service.place), (name) => at((service) => service.place === name)),
    groups: withGroups ? breakdown(people.flatMap((person) => person.groups), (name) => at(() => true, people.filter((person) => person.groups.includes(name)))) : [],
    departments: [...new Set(items.map((service) => service.department))].map((id) => ({ id, name: `Abteilung ${id}`, ...at((service) => service.department === id) })),
    people,
  }
}

export function attendanceReport(
  items: AttendanceReportService[],
  members: AttendanceReportPerson[],
  staff: AttendanceReportPerson[] = [],
): AttendanceReport {
  return {
    period: { date_from: '2026-01-01', date_to: '2026-12-31' },
    groups: [{ id: 7, name: 'Gruppe 1' }],
    services: { count: items.length, hours: items.reduce((sum, service) => sum + service.hours, 0), items },
    thresholds: { low_rate: 50, low_rate_min_records: 4, decline_points: 25, missed_in_a_row: 3 },
    members: reportGroup(members, items, true),
    staff: reportGroup(staff, items, false),
  }
}

/** A whole year with many people, to look at page breaks. */
export function largeReport(memberCount = 58, staffCount = 8): AttendanceReport {
  const places = ['Gerätehaus', 'Übungsplatz am Kanal', 'Sporthalle', 'Stadtwald']
  const topics = ['Löschangriff', 'Funk und Kommunikation', 'Leinen und Leitern', 'Nachtwanderung', 'Erste Hilfe']
  const items = Array.from({ length: 42 }, (_, index) => {
    const day = new Date(Date.UTC(2026, 0, 6 + index * 8.5)).toISOString().slice(0, 10)
    return reportService(index + 1, day, { place: places[index % 4], topic: topics[index % 5], hours: 2 + (index % 3) / 2 })
  })
  const entries = (seed: number) =>
    items.map((_, index) => 'AAAAEAFAAE'[(seed * 7 + index * (3 + (seed % 4))) % 10]).join('')
  const surnames = ['Arnold', 'Becker', 'Dietz', 'Engel', 'Fuchs', 'Günther', 'Hoffmann', 'Jansen', 'Krüger', 'Lang', 'Möller', 'Neumann']
  const first = ['Ada', 'Ben', 'Carla', 'Deniz', 'Emil', 'Finja', 'Greta']
  const name = (index: number, total: number) =>
    `${surnames[Math.floor((index * surnames.length) / total)]}, ${first[index % first.length]}`
  return attendanceReport(
    items,
    Array.from({ length: memberCount }, (_, index) =>
      reportPerson(index + 1, name(index, memberCount), entries(index), { groups: [`Gruppe ${(index % 3) + 1}`] })),
    Array.from({ length: staffCount }, (_, index) => reportPerson(index + 1, name(index, staffCount), entries(index + 60))),
  )
}

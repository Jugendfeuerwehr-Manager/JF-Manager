import { describe, expect, it } from 'vitest'
import { comparable, compareRates, comparison, entryState, matrixDepartments, reportParts, serviceDay } from '../attendanceReport'
import { attendanceReport, reportPerson, reportService } from './attendanceReportFixture'

const items = [reportService(1, '2026-03-02'), reportService(2, '2026-03-09', { department: 2 }), reportService(3, '2026-04-06')]

describe('attendance report helpers', () => {
  it('compares with the previous year in words', () => {
    expect(comparison(12, 9)).toBe('3 mehr als im Vorjahr')
    expect(comparison(12, 14.5)).toBe('2,5 weniger als im Vorjahr')
    expect(comparison(3, 3)).toBe('wie im Vorjahr')
    // The difference of the rounded rates, as both are shown.
    expect(compareRates(79.6, 79.4)).toBe('1 Punkt mehr als im Vorjahr')
    expect(compareRates(70, 80)).toBe('10 Punkte weniger als im Vorjahr')
    expect(compareRates(null, 80)).toBe('')
  })

  it('compares with nothing when the previous year is empty', () => {
    const report = attendanceReport(items, [reportPerson(1, 'Aktiv, Ada', 'A-E')])
    expect(comparable(report, 'members')).toBe(report.members)
    expect(comparable(report, 'staff')).toBeNull()
    expect(comparable(null, 'members')).toBeNull()
  })

  it('reads entries and days', () => {
    const person = reportPerson(1, 'Aktiv, Ada', 'A-E')
    expect([0, 1, 2, 3].map((index) => entryState(person, index))).toEqual(['A', null, 'E', null])
    expect(serviceDay(items[0]!)).toBe('Mo, 02.03.2026')
  })

  it('leads with members unless only the team is wanted', () => {
    expect(reportParts('both')).toEqual({ main: 'members', second: 'staff' })
    expect(reportParts('members')).toEqual({ main: 'members', second: null })
    expect(reportParts('staff')).toEqual({ main: 'staff', second: null })
  })

  it('builds one grid per department with only the people who have entries there', () => {
    const report = attendanceReport(items, [reportPerson(1, 'Aktiv, Ada', 'A-E'), reportPerson(2, 'Bald, Ben', '-F-')], [reportPerson(9, 'Lehr, Alex', 'A--')])
    const names = (people: { list_name: string }[]) => people.map((person) => person.list_name)
    const [first, second] = matrixDepartments(report, 'both')
    expect([first!.id, first!.columns, names(first!.members), names(first!.staff)]).toEqual([1, [0, 2], ['Aktiv, Ada'], ['Lehr, Alex']])
    expect([second!.id, second!.columns, names(second!.members), names(second!.staff)]).toEqual([2, [1], ['Bald, Ben'], []])
    expect(matrixDepartments(report, 'staff').map((matrix) => matrix.id)).toEqual([1])
  })
})

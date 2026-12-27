import { describe, expect, it } from 'vitest'
import { buildAttendanceReportPdf, type ReportPdfOptions } from '../attendanceReportPdf'
import { attendanceReport, largeReport, reportPerson, reportService } from './attendanceReportFixture'

const base = {
  previous: null,
  people: 'both',
  sections: ['overview', 'people', 'matrix', 'services'],
  theme: { brandColor: '#b91c1c', orgName: 'Jugendfeuerwehr Musterstadt', logo: null },
  labels: { members: 'Kinder', staff: 'Trainer' },
  departments: [{ id: 1, name: 'Mitte' }, { id: 2, name: 'Nord' }],
  today: new Date(2026, 11, 28),
} satisfies Omit<ReportPdfOptions, 'report'>

type Page = { stack: unknown[]; pageBreak?: string; pageOrientation?: string }
const pagesOf = (options: ReportPdfOptions) => buildAttendanceReportPdf(options).content as unknown as Page[]

describe('attendance report PDF', () => {
  it('uses the terms of the organisation and leaves warnings out', () => {
    const items = [reportService(1, '2026-03-02')]
    const text = JSON.stringify(buildAttendanceReportPdf({
      ...base,
      report: attendanceReport(items, [reportPerson(1, 'Aktiv, Ada', 'A', { warnings: ['low_rate'] })], [reportPerson(9, 'Lehr, Alex', 'A')]),
    }))
    expect(text).toContain('Anwesenheit 2026')
    expect(text).toContain('Kinder ohne Trainer')
    expect(text).toContain('Trainer anwesend')
    expect(text).not.toMatch(/Betreu|Geringe Teilnahme|undefined|NaN/)
  })

  it('hides topic and place of hidden services', () => {
    const items = [reportService(1, '2026-03-02'), reportService(2, '2026-03-09', { restricted: true, topic: 'Geheime Planung', place: 'Geheimer Ort' })]
    const report = attendanceReport(items, [reportPerson(1, 'Aktiv, Ada', 'A-')], [reportPerson(9, 'Lehr, Alex', 'AA')])
    for (const options of [{ ...base, report }, { ...base, report, people: 'staff' as const }, { ...base, report, person: report.staff.people[0] }]) {
      const text = JSON.stringify(buildAttendanceReportPdf(options))
      expect(text).not.toContain('Geheim')
      expect(text).toContain('Interner Dienst')
    }
  })

  it('spreads many people evenly over landscape sheets and names each part', () => {
    const pages = pagesOf({ ...base, report: largeReport(), sections: ['matrix'] })
    // 58 members, 8 of the team, two totals and a head: three sheets per half-year.
    expect(pages).toHaveLength(6)
    expect(buildAttendanceReportPdf({ ...base, report: largeReport(), sections: ['matrix'] }).pageOrientation).toBe('landscape')
    expect(pages.slice(1).every((page) => page.pageBreak === 'before' && page.pageOrientation === 'landscape')).toBe(true)
    const heads = pages.map((page) => JSON.stringify(page.stack[0]))
    expect(heads[0]).toContain('Januar 2026 bis Juni 2026')
    expect(heads[0]).toContain('Arnold bis')
    expect(heads[0]).toContain('Blatt 1 von 3')
    expect(heads[2]).toContain('und Trainer, Blatt 3 von 3')
    expect(heads[3]).toContain('Juli 2026 bis Dezember 2026')
  })

  it('returns to portrait after the grid', () => {
    const pages = pagesOf({ ...base, report: largeReport() })
    expect(pages[pages.length - 1]!.pageOrientation).toBe('portrait')
  })

  it('repeats title and heads of the people table and compares with the previous year', () => {
    const report = largeReport()
    const table = (pagesOf({ ...base, report, previous: report, sections: ['people'] })[0]!.stack[0] as { table: { headerRows: number; body: unknown[][] } }).table
    expect(table.headerRows).toBe(2)
    expect(table.body).toHaveLength(2 + 58 + 1)
    expect(JSON.stringify(table.body[1])).toContain('Vorjahr')
  })

  it('creates one record per person, or just the chosen one', () => {
    const report = largeReport(12, 0)
    expect(pagesOf({ ...base, report, sections: ['records'] })).toHaveLength(12)
    const single = buildAttendanceReportPdf({ ...base, report, person: report.members.people[2] })
    expect(single.content).toHaveLength(1)
    expect(JSON.stringify(single)).toContain('Teilnahmenachweis 2026. Mitte, Gruppe 3.')
    expect(JSON.stringify(single)).toContain('Unterschrift')
  })
})

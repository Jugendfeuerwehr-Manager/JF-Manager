import { describe, expect, it } from 'vitest'
import { formatRate, isIsoDate, isReportRange, mainYear, periodTitle, previousYear, reportPeriod } from '../reportPeriod'

describe('reportPeriod', () => {
  const today = new Date(2026, 9, 7)

  it('covers whole months up to today', () => {
    expect(reportPeriod('3m', today)).toEqual({ date_from: '2026-08-01', date_to: '2026-10-07' })
    expect(reportPeriod('12m', today)).toEqual({ date_from: '2025-11-01', date_to: '2026-10-07' })
    expect(reportPeriod('year', today)).toEqual({ date_from: '2026-01-01', date_to: '2026-10-07' })
  })

  it('crosses the year boundary', () => {
    expect(reportPeriod('6m', new Date(2026, 1, 15))).toEqual({ date_from: '2025-09-01', date_to: '2026-02-15' })
  })

  it('covers the whole last year', () => {
    expect(reportPeriod('lastyear', today)).toEqual({ date_from: '2025-01-01', date_to: '2025-12-31' })
  })

  it('shifts a period by one year, also from a leap day', () => {
    expect(previousYear({ date_from: '2023-03-01', date_to: '2024-02-29' })).toEqual({ date_from: '2022-03-01', date_to: '2023-02-28' })
  })

  it('names a year only when the period is that year', () => {
    expect(periodTitle({ date_from: '2025-01-01', date_to: '2025-12-31' }, today)).toBe('2025')
    expect(periodTitle({ date_from: '2026-01-01', date_to: '2026-10-07' }, today)).toBe('2026')
    expect(periodTitle({ date_from: '2026-01-01', date_to: '2026-06-30' }, today)).toBe('01.01.2026 bis 30.06.2026')
  })

  it('names the calendar year a period mostly lies in', () => {
    expect(mainYear(reportPeriod('12m', today))).toBe(2026)
    expect(mainYear(reportPeriod('12m', new Date(2026, 1, 15)))).toBe(2025)
    expect(mainYear(reportPeriod('lastyear', today))).toBe(2025)
  })

  it('accepts only existing days', () => {
    expect(isIsoDate('2026-02-28')).toBe(true)
    expect(isIsoDate('2026-02-30')).toBe(false)
    expect(isIsoDate('')).toBe(false)
  })

  it('validates URL values and formats rates', () => {
    expect(isReportRange('6m')).toBe(true)
    expect(isReportRange('2y')).toBe(false)
    expect(formatRate(66.7)).toBe('67 %')
    expect(formatRate(null)).toBe('–')
  })
})

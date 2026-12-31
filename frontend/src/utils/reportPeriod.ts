/**
 * Periods for the attendance evaluation (UX-04.3); all dates are local calendar days.
 */

export type ReportRange = 'year' | 'lastyear' | '12m' | '6m' | '3m' | 'custom'

export interface ReportPeriod {
  date_from: string
  date_to: string
}

export const REPORT_RANGES: { value: ReportRange; label: string }[] = [
  { value: 'year', label: 'Dieses Jahr' },
  { value: 'lastyear', label: 'Letztes Jahr' },
  { value: '12m', label: 'Letzte 12 Monate' },
  { value: '6m', label: 'Letzte 6 Monate' },
  { value: '3m', label: 'Letzte 3 Monate' },
  { value: 'custom', label: 'Eigener Zeitraum' }
]

export function isReportRange(value: string): value is ReportRange {
  return REPORT_RANGES.some((range) => range.value === value)
}

/** "2026-03-31" as typed into a date field; rejects impossible days. */
export function isIsoDate(value: string): boolean {
  return /^\d{4}-\d{2}-\d{2}$/.test(value) && isoDate(new Date(`${value}T12:00:00`)) === value
}

function isoDate(date: Date): string {
  const month = String(date.getMonth() + 1).padStart(2, '0')
  const day = String(date.getDate()).padStart(2, '0')
  return `${date.getFullYear()}-${month}-${day}`
}

/** Whole months up to today, e.g. 3 months in October start on 1 August. */
export function reportPeriod(range: Exclude<ReportRange, 'custom'>, today = new Date()): ReportPeriod {
  if (range === 'lastyear') {
    const year = today.getFullYear() - 1
    return { date_from: `${year}-01-01`, date_to: `${year}-12-31` }
  }
  const start =
    range === 'year'
      ? new Date(today.getFullYear(), 0, 1)
      : new Date(today.getFullYear(), today.getMonth() - (Number.parseInt(range, 10) - 1), 1)
  return { date_from: isoDate(start), date_to: isoDate(today) }
}

/** The calendar year that covers most of a period of up to a year: the one its middle lies in. */
export function mainYear(period: ReportPeriod): number {
  const [from, to] = [period.date_from, period.date_to].map((day) => new Date(`${day}T12:00:00`).getTime())
  return new Date((from! + to!) / 2).getFullYear()
}

/** The years an annual report can be made for, newest first. */
export function reportYears(today = new Date()): number[] {
  return Array.from({ length: 6 }, (_, index) => today.getFullYear() - index)
}

/** The same days one year earlier; 29 February becomes the 28th. */
export function previousYear(period: ReportPeriod): ReportPeriod {
  const back = (value: string) => {
    const shifted = `${Number(value.slice(0, 4)) - 1}${value.slice(4)}`
    return shifted.endsWith('-02-29') ? shifted.replace(/29$/, '28') : shifted
  }
  return { date_from: back(period.date_from), date_to: back(period.date_to) }
}

/** "2026-03-31" (or an ISO datetime) → "31.03.2026" */
export function formatDay(value: string): string {
  return `${value.slice(8, 10)}.${value.slice(5, 7)}.${value.slice(0, 4)}`
}

/** "2026" for periods inside one year that start on 1 January, otherwise both days. */
export function periodTitle(period: ReportPeriod, today = new Date()): string {
  const year = period.date_from.slice(0, 4)
  const wholeYear = period.date_from === `${year}-01-01` && (period.date_to === `${year}-12-31` || period.date_to === isoDate(today))
  return wholeYear && period.date_to.startsWith(year) ? year : `${formatDay(period.date_from)} bis ${formatDay(period.date_to)}`
}

/** "2026-03" → "Mär 26" */
export function formatMonth(key: string, style: 'short' | 'long' = 'short'): string {
  const [year, month] = key.split('-').map(Number)
  const date = new Date(year ?? 1970, (month ?? 1) - 1, 1)
  return style === 'long'
    ? date.toLocaleDateString('de-DE', { month: 'long', year: 'numeric' })
    : date.toLocaleDateString('de-DE', { month: 'short', year: '2-digit' }).replace('.', '')
}

export function formatRate(rate: number | null): string {
  return rate === null ? '–' : `${rate.toLocaleString('de-DE', { maximumFractionDigits: 0 })} %`
}

import { toIsoDateLocal } from '@/utils/dateParsing'

/** What the calendar asks for a month (0-based, may run over the year): the month and its neighbours. */
export function calendarRequest(year: number, month: number) {
  return {
    date_from: toIsoDateLocal(new Date(year, month - 1, 1)),
    date_to: toIsoDateLocal(new Date(year, month + 2, 0)),
    limit: 200,
  }
}

import type { AssetRef, WorkOrder, WorkPackage, WorkshopStation } from '@/types/equipment'
import { toIsoDate } from '@/utils/calendarLayout'
import { formatDay } from '@/utils/equipmentDue'

export type Station = WorkshopStation & { id: number }

export const pieces = (count: number) => (count === 1 ? '1 Stück' : `${count} Stücke`)
export const assetLabel = (asset: AssetRef) => [asset.name, asset.number].filter(Boolean).join(' ')

/** A check starts with "planned = deadline"; only another day (or a day without a deadline) is a real appointment. */
export function isScheduled(entry: { planned_for: string | null; due_date: string | null }): boolean {
  return !!entry.planned_for && entry.planned_for !== entry.due_date
}

export interface PackageUrgency { text: string; late: boolean }

/** The one thing to know about a package: blocked, overdue, planned or due. */
export function urgency(item: WorkPackage, today: string): PackageUrgency {
  if (item.source === 'defect' || item.source === 'recall') return { text: 'gesperrt', late: true }
  if (item.source === 'missing') return { text: 'fehlt', late: true }
  if (item.due_date && item.due_date < today) return { text: `überfällig seit ${formatDay(item.due_date)}`, late: true }
  if (isScheduled(item)) {
    const late = item.planned_for! < today || (!!item.due_date && item.planned_for! > item.due_date)
    return { text: `Termin ${formatDay(item.planned_for!)}`, late }
  }
  if (item.due_date) return { text: `Frist ${formatDay(item.due_date)}`, late: false }
  return { text: 'ohne Termin', late: false }
}

/** Blocked, missing and overdue packages first; the server already sorts the rest by date. */
export function byUrgency(packages: WorkPackage[], today: string): WorkPackage[] {
  return [...packages].sort((a, b) => Number(urgency(b, today).late) - Number(urgency(a, today).late))
}

/** The earliest station that still holds one of the orders. */
export function currentStation(orders: WorkOrder[], stations: Station[]): number {
  const found = stations.findIndex((station) => orders.some((order) => order.station === station.id))
  return Math.max(found, 0)
}

/** Checks, defects and recalls end with a recorded check or repair, not by moving the card. */
export const needsProof = (order: WorkOrder) => !!order.inspection_code || ['defect', 'recall'].includes(order.source) || order.asset.status === 'defect'

function addDays(iso: string, days: number): string {
  const date = new Date(`${iso}T00:00:00`)
  date.setDate(date.getDate() + days)
  return toIsoDate(date)
}
/** Public holidays that apply in every German state. */
function isHoliday(iso: string): boolean {
  if (['01-01', '05-01', '10-03', '12-25', '12-26'].includes(iso.slice(5))) return true
  const year = Number(iso.slice(0, 4))
  // Easter Sunday, valid for 1900 to 2099 (Gauss)
  const d = (19 * (year % 19) + 24) % 30
  const e = (2 * (year % 4) + 4 * (year % 7) + 6 * d + 5) % 7
  const late = (d === 29 && e === 6) || (d === 28 && e === 6 && year % 19 > 10) ? 7 : 0
  const easter = addDays(`${year}-03-22`, d + e - late)
  return [-2, 1, 39, 50].some((days) => addDays(easter, days) === iso)
}
const isDayOff = (iso: string) => [0, 6].includes(new Date(`${iso}T00:00:00`).getDay()) || isHoliday(iso)

/**
 * Suggested day: a day on which the same workshop already works before the deadline, otherwise a working day about one week
 * before it. Never in the past.
 */
export function suggestDay(item: WorkPackage, all: WorkPackage[], today: string): string {
  const tomorrow = addDays(today, 1)
  const inTime = (day: string) => day >= tomorrow && (!item.due_date || item.due_date < tomorrow || day <= item.due_date)
  const busy = all
    .filter((other) => other.workshop.id === item.workshop.id && other.key !== item.key && isScheduled(other))
    .map((other) => other.planned_for!)
    .filter(inTime)
    .sort()
  if (busy[0]) return busy[0]
  let day = item.due_date ? addDays(item.due_date, -7) : tomorrow
  if (day < tomorrow) day = tomorrow
  while (isDayOff(day)) day = addDays(day, 1)
  return day
}

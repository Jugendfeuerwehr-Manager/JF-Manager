const HOUR = 3_600_000
const pad = (value: number) => String(value).padStart(2, '0')

/** "HH:MM" in local time, empty without a value. */
export function toClock(value: string | null | undefined): string {
  if (!value) return ''
  const date = new Date(value)
  return `${pad(date.getHours())}:${pad(date.getMinutes())}`
}

/**
 * Turns a clock time into a timestamp. The day comes from the reference (alarm or the time before): a clock time
 * more than an hour before the reference means the next day, e.g. alarm at 23:40 and return at 01:10.
 */
export function clockAfter(reference: string, clock: string): string | null {
  const match = /^(\d{2}):(\d{2})$/.exec(clock)
  if (!match) return null
  const start = new Date(reference)
  const date = new Date(start)
  date.setHours(Number(match[1]), Number(match[2]), 0, 0)
  if (date.getTime() < start.getTime() - HOUR) date.setDate(date.getDate() + 1)
  return date.toISOString()
}

export function formatClock(value: string | null | undefined): string {
  return value ? `${toClock(value)} Uhr` : ''
}

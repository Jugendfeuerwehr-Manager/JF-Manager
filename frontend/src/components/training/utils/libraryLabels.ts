import type { LibraryBlockList } from '@/types/training'

export function formatLibraryDate(iso: string, withYear = true): string {
  return new Date(`${iso.slice(0, 10)}T12:00:00`).toLocaleDateString('de-DE', {
    day: '2-digit',
    month: '2-digit',
    ...(withYear ? { year: 'numeric' } : {}),
  })
}

/** "14× · zuletzt 12.11.2026" or "noch nie verwendet". */
export function usageLabel(block: Pick<LibraryBlockList, 'usage_count' | 'last_used_date'>): string {
  if (!block.usage_count) return 'noch nie verwendet'
  if (!block.last_used_date) return `${block.usage_count}× verwendet`
  return `${block.usage_count}× · zuletzt ${formatLibraryDate(block.last_used_date)}`
}

export function countLabel(count: number, one: string, many: string): string {
  return `${count} ${count === 1 ? one : many}`
}

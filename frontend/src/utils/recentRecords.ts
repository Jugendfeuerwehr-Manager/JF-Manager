import type { SearchReference } from '@/types/search'

const STORAGE_KEY = 'jf.recentRecords'
const MAX_RECORDS = 6

/**
 * Records opened from the search in this browser session. Only type and ID are
 * kept; the server supplies the titles again after checking the rights.
 */
export function readRecentRecords(): SearchReference[] {
  try {
    const stored: unknown = JSON.parse(sessionStorage.getItem(STORAGE_KEY) ?? '[]')
    if (!Array.isArray(stored)) return []
    return stored
      .filter((entry): entry is SearchReference => typeof entry?.kind === 'string' && Number.isInteger(entry?.id))
      .slice(0, MAX_RECORDS)
  } catch {
    return []
  }
}

export function rememberRecord({ kind, id }: SearchReference): void {
  const others = readRecentRecords().filter(entry => entry.kind !== kind || entry.id !== id)
  try {
    sessionStorage.setItem(STORAGE_KEY, JSON.stringify([{ kind, id }, ...others].slice(0, MAX_RECORDS)))
  } catch {
    // Storage may be unavailable (private mode); the list then stays empty.
  }
}

export function forgetRecentRecords(): void {
  try {
    sessionStorage.removeItem(STORAGE_KEY)
  } catch {
    // Nothing was stored.
  }
}

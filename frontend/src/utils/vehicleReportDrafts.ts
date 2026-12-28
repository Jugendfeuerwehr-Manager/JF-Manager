import type { VehicleReportDraft } from '@/types/operations'

/**
 * Unsent changes of a vehicle report on this device. Only IDs, times and answers are kept, no names. A draft belongs
 * to one account, disappears once the server has it and is removed on logout (tablets are shared).
 */
const PREFIX = 'jfm-vehicle-report:'
export interface StoredDraft { revision: number; savedAt: string; parts: Partial<VehicleReportDraft> }

const keyOf = (user: number, line: number) => `${PREFIX}${user}:${line}`

export function readDraft(user: number, line: number): StoredDraft | null {
  try {
    const draft = JSON.parse(localStorage.getItem(keyOf(user, line)) ?? 'null') as StoredDraft | null
    return draft && typeof draft.revision === 'number' && draft.parts ? draft : null
  } catch {
    return null
  }
}

/** False when the browser refuses to store it (private mode, storage full). */
export function writeDraft(user: number, line: number, draft: StoredDraft): boolean {
  try {
    localStorage.setItem(keyOf(user, line), JSON.stringify(draft))
    return true
  } catch {
    return false
  }
}

export function dropDraft(user: number, line: number) {
  try { localStorage.removeItem(keyOf(user, line)) } catch { /* nothing stored */ }
}

export function dropAllDrafts() {
  try {
    Object.keys(localStorage).filter((key) => key.startsWith(PREFIX)).forEach((key) => localStorage.removeItem(key))
  } catch { /* nothing stored */ }
}

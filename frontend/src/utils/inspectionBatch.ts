/** Mehrere Prüfungen auf einmal erfassen (Bestand-Auswahl oder Prüfbericht): Vorbelegung und „für alle“. */
import type { BatchAsset, BatchEntry } from '@/types/equipment'

/** Prüfart vorbelegen: die fälligste (Liste kommt fälligste zuerst), bevorzugt ein bestimmter Kurzname. */
export function entryFor(asset: BatchAsset, extra: Partial<BatchEntry> = {}, preferCode?: string): BatchEntry {
  const preferred = preferCode ? asset.types.find((t) => t.code.toUpperCase() === preferCode.toUpperCase()) : undefined
  return {
    asset,
    include: true,
    typeId: (preferred ?? asset.types[0])?.id ?? null,
    result: 'passed',
    notes: '',
    ...extra,
  }
}

/** Prüfarten, die bei den gewählten Stücken vorkommen, mit Anzahl (für „Prüfart für alle“). */
export function typeChoices(entries: BatchEntry[]): { code: string; name: string; count: number }[] {
  const counts = new Map<string, { code: string; name: string; count: number }>()
  for (const entry of entries) {
    if (!entry.include) continue
    for (const type of entry.asset.types) {
      const key = type.code.toUpperCase()
      const current = counts.get(key) ?? { code: type.code, name: type.name, count: 0 }
      current.count += 1
      counts.set(key, current)
    }
  }
  return [...counts.values()].sort((a, b) => b.count - a.count || a.name.localeCompare(b.name, 'de'))
}

/** Prüfart für alle gewählten Stücke setzen, die sie kennen; liefert, bei wie vielen es nicht ging. */
export function setTypeForAll(entries: BatchEntry[], code: string): number {
  let missing = 0
  for (const entry of entries) {
    if (!entry.include) continue
    const type = entry.asset.types.find((t) => t.code.toUpperCase() === code.toUpperCase())
    if (type) entry.typeId = type.id
    else missing += 1
  }
  return missing
}

export function setResultForAll(entries: BatchEntry[], result: BatchEntry['result']) {
  for (const entry of entries) if (entry.include) entry.result = result
}

export function readyItems(entries: BatchEntry[]) {
  return entries
    .filter((e) => e.include && e.typeId)
    .map((e) => ({ asset: e.asset.id, type: e.typeId as number, result: e.result, notes: e.notes.trim() || undefined }))
}

export function counts(entries: BatchEntry[]) {
  const included = entries.filter((e) => e.include)
  return {
    included: included.length,
    passed: included.filter((e) => e.result === 'passed').length,
    failed: included.filter((e) => e.result === 'failed').length,
    withoutType: included.filter((e) => !e.typeId).length,
  }
}

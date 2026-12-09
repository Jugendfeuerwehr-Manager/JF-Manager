/** Mehrere Prüfungen auf einmal erfassen (Bestand-Auswahl oder Prüfbericht): Vorbelegung und „für alle“. */
import type { BatchAsset, BatchEntry, ReportMatch } from '@/types/equipment'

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
  const items: { asset: number; type: number; result: BatchEntry['result']; notes?: string }[] = []
  for (const e of entries) {
    if (!e.include || !e.typeId) continue
    items.push({ asset: e.asset.id, type: e.typeId, result: e.result, notes: e.notes.trim() || undefined })
    // Zusatzeintrag aus demselben Bericht (z. B. Wäsche): ausgeführt = bestanden
    if (e.alsoInclude && e.alsoTypeId && e.alsoTypeId !== e.typeId)
      items.push({ asset: e.asset.id, type: e.alsoTypeId, result: 'passed', notes: undefined })
  }
  return items
}

/** Zeile aus einem Prüfbericht-Treffer: Vorschläge des Servers übernehmen. */
export function entryFromReport(match: ReportMatch): BatchEntry {
  const notes = [
    match.summary ? `Bericht: ${match.summary}` : '',
    match.limited ? 'in Ordnung mit Einschränkungen' : '',
  ].filter(Boolean).join(' · ')
  const entry = entryFor(match.asset, {
    code: match.code,
    line: match.line,
    result: match.suggest_failed ? 'failed' : 'passed',
    notes: notes.slice(0, 200),
    summary: match.summary,
    holderMismatch: match.holder_mismatch || undefined,
    alsoTypeId: match.also_type ?? null,
    alsoInclude: Boolean(match.also_type),
  })
  if (match.suggested_type && match.asset.types.some((t) => t.id === match.suggested_type)) entry.typeId = match.suggested_type
  return entry
}

export function counts(entries: BatchEntry[]) {
  const included = entries.filter((e) => e.include)
  return {
    included: included.length,
    passed: included.filter((e) => e.result === 'passed').length,
    failed: included.filter((e) => e.result === 'failed').length,
    withoutType: included.filter((e) => !e.typeId).length,
    extra: included.filter((e) => e.alsoInclude && e.alsoTypeId).length,
  }
}

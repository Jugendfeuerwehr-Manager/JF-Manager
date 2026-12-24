import { describe, expect, it } from 'vitest'
import type { BatchAsset } from '@/types/equipment'
import { counts, entryFor, entryFromReport, readyItems, setResultForAll, setTypeForAll, typeChoices } from './inspectionBatch'

const jacket: BatchAsset = {
  id: 1, name: 'Jacke', number: 'J1', barcode: '30001234', size: 'L', group: { code: 'KLD', name: 'Kleidung' }, place_label: '', status: 'ready',
  types: [
    { id: 11, code: 'SICHT', name: 'Sichtprüfung', checklist: [], due_date: '2026-12-01', overdue: true },
    { id: 12, code: 'WASCH', name: 'Wäsche', checklist: [], due_date: null, overdue: false },
  ],
}
const trousers: BatchAsset = { ...jacket, id: 2, name: 'Hose', types: [{ id: 21, code: 'wasch', name: 'Wäsche', checklist: [], due_date: null, overdue: false }] }

describe('inspectionBatch', () => {
  it('preselects the most urgent type or a preferred code', () => {
    expect(entryFor(jacket).typeId).toBe(11)
    expect(entryFor(jacket, {}, 'wasch').typeId).toBe(12)
    expect(entryFor({ ...jacket, types: [] }).typeId).toBeNull()
  })

  it('offers types by how many pieces know them and sets them for all', () => {
    const entries = [entryFor(jacket), entryFor(trousers)]
    expect(typeChoices(entries).map((c) => [c.code.toUpperCase(), c.count])).toEqual([['WASCH', 2], ['SICHT', 1]])
    expect(setTypeForAll(entries, 'SICHT')).toBe(1)
    expect(setTypeForAll(entries, 'WASCH')).toBe(0)
    expect(entries.map((e) => e.typeId)).toEqual([12, 21])
  })

  it('only sends included entries with a type and counts results', () => {
    const entries = [entryFor(jacket), entryFor(trousers), entryFor({ ...jacket, id: 3, types: [] })]
    entries[1]!.include = false
    setResultForAll(entries, 'failed')
    expect(entries[1]!.result).toBe('passed')
    expect(readyItems(entries)).toEqual([{ asset: 1, type: 11, result: 'failed', notes: undefined }])
    expect(counts(entries)).toEqual({ included: 2, passed: 0, failed: 2, withoutType: 1, extra: 0 })
  })

  it('takes report suggestions and adds the extra cleaning entry', () => {
    const withWash: BatchAsset = { ...jacket, types: [...jacket.types, { id: 13, code: 'TE', name: 'Turnusprüfung Extern', kind: 'inspection', checklist: [], due_date: null, overdue: false }] }
    const entry = entryFromReport({
      code: '31021715', line: 'Jacke', suggest_failed: false, limited: true, summary: '14× i.O', holder_mismatch: 'Emil Speicher',
      suggested_type: 13, also_type: 12, asset: withWash,
    })
    expect([entry.typeId, entry.alsoTypeId, entry.alsoInclude, entry.holderMismatch]).toEqual([13, 12, true, 'Emil Speicher'])
    expect(entry.notes).toBe('Bericht: 14× i.O · in Ordnung mit Einschränkungen')
    expect(readyItems([entry]).map((i) => i.type)).toEqual([13, 12])
    entry.alsoInclude = false
    expect(readyItems([entry]).map((i) => i.type)).toEqual([13])
  })
})

import { describe, expect, it } from 'vitest'
import type { AssetDetail } from '@/types/equipment'
import { changedFields, copyForm, emptyForm, formFromAsset, limitHint, nextNumber } from './assetForm'

const asset = {
  id: 1,
  name: 'Hohlstrahlrohr',
  number: 'H-09',
  barcode: '111',
  barcode2: '',
  inventory_number: 'INV-1',
  serial_number: 'S1',
  model: 'C 52',
  category: 'Armaturen',
  manufacturer: 'AWG',
  size: '',
  plate: '',
  location: 'Gerätehaus',
  vehicle: { id: 7, name: 'HLF20', number: '9', plate: 'HD-FL 461' },
  compartment: 'G3',
  built_year: 2019,
  purchase_date: '2019-05-01',
  in_service_since: '2019-06-01',
  retire_by: null,
  max_washes: null,
  notes: '',
} as unknown as AssetDetail

describe('assetForm', () => {
  it('reads an asset including the vehicle id', () => {
    const form = formFromAsset(asset)
    expect(form.vehicle).toBe(7)
    expect(form.built_year).toBe(2019)
  })

  it('copies everything but identifiers and life-cycle dates', () => {
    const form = copyForm(asset)
    expect([form.name, form.model, form.manufacturer, form.vehicle, form.compartment]).toEqual(['Hohlstrahlrohr', 'C 52', 'AWG', 7, 'G3'])
    expect([form.number, form.barcode, form.inventory_number, form.serial_number]).toEqual(['', '', '', ''])
    expect(form.purchase_date).toBeNull()
  })

  it('sends only what changed, trimmed', () => {
    const original = formFromAsset(asset)
    const current = { ...original, size: ' XL ', notes: '' }
    expect(changedFields(original, current)).toEqual({ size: 'XL' })
    expect(changedFields(original, { ...original, built_year: null })).toEqual({ built_year: null })
    expect(changedFields(emptyForm(), { ...emptyForm(), name: '  ' })).toEqual({})
    // geleerte Zahl/Datum aus <input type="number|date"> kommt als "" → null
    expect(changedFields(original, { ...original, built_year: '' as unknown as number, purchase_date: '' })).toEqual({ built_year: null, purchase_date: null })
  })

  it('counts numbers up and keeps leading zeros', () => {
    expect(nextNumber('H-09')).toBe('H-10')
    expect(nextNumber('12')).toBe('13')
    expect(nextNumber('PA-007a')).toBe('PA-008a')
    expect(nextNumber('ohne')).toBe('')
  })

  it('warns close to the MP-FEUER length', () => {
    expect(limitHint('name', 'kurz')).toBe('')
    expect(limitHint('name', 'x'.repeat(25))).toBe('25/30')
    expect(limitHint('notes', 'x'.repeat(500))).toBe('')
  })
})

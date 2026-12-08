/** Stammdaten-Formular für Geräte & PSA (anlegen, „ähnliches Stück“, bearbeiten). */
import type { AssetDetail } from '@/types/equipment'

export interface AssetForm {
  name: string
  number: string
  barcode: string
  barcode2: string
  inventory_number: string
  serial_number: string
  model: string
  category: string
  manufacturer: string
  size: string
  plate: string
  location: string
  vehicle: number | null
  compartment: string
  built_year: number | null
  purchase_date: string | null
  in_service_since: string | null
  retire_by: string | null
  max_washes: number | null
  notes: string
}

/** Feldlängen in MP-FEUER (<G>_STAMM) - länger Eingegebenes würde dort abgeschnitten. */
export const MPF_LIMITS: Partial<Record<keyof AssetForm, number>> = {
  name: 30,
  number: 15,
  barcode: 30,
  barcode2: 30,
  inventory_number: 30,
  serial_number: 25,
  model: 30,
  category: 30,
  manufacturer: 30,
  size: 15,
  plate: 15,
  location: 30,
  compartment: 10,
}

/** Eindeutig je Stück: beim „ähnlichen Stück“ leer, beim „Speichern & nächstes“ wieder geleert. */
export const UNIQUE_FIELDS = ['number', 'barcode', 'barcode2', 'inventory_number', 'serial_number', 'plate'] as const

export function emptyForm(): AssetForm {
  return {
    name: '',
    number: '',
    barcode: '',
    barcode2: '',
    inventory_number: '',
    serial_number: '',
    model: '',
    category: '',
    manufacturer: '',
    size: '',
    plate: '',
    location: '',
    vehicle: null,
    compartment: '',
    built_year: null,
    purchase_date: null,
    in_service_since: null,
    retire_by: null,
    max_washes: null,
    notes: '',
  }
}

export function formFromAsset(asset: AssetDetail): AssetForm {
  const form = emptyForm()
  for (const key of Object.keys(form) as (keyof AssetForm)[]) {
    if (key === 'vehicle') form.vehicle = asset.vehicle?.id ?? null
    else (form as unknown as Record<string, unknown>)[key] = (asset as unknown as Record<string, unknown>)[key] ?? (form as unknown as Record<string, unknown>)[key]
  }
  return form
}

/** Vorlage für ein ähnliches Stück: alles außer den eindeutigen Kennungen; Lebenslaufdaten starten neu. */
export function copyForm(asset: AssetDetail): AssetForm {
  const form = formFromAsset(asset)
  for (const key of UNIQUE_FIELDS) form[key] = ''
  form.purchase_date = null
  form.in_service_since = null
  form.retire_by = null
  return form
}

/** Nur geänderte Felder (PATCH) - so bleiben in MP-FEUER Spalten unberührt, die niemand angefasst hat. */
export function changedFields(original: AssetForm, current: AssetForm): Partial<AssetForm> {
  const changes: Partial<AssetForm> = {}
  for (const key of Object.keys(current) as (keyof AssetForm)[]) {
    const before = normalize(original[key])
    const after = normalize(current[key])
    if (before === after) continue
    const value = current[key]
    ;(changes as Record<string, unknown>)[key] =
      NULLABLE.has(key) && (value === '' || value === undefined) ? null : typeof value === 'string' ? value.trim() : value
  }
  return changes
}

/** Zahlen und Daten: geleertes Feld = ``null`` (nicht ``""``). */
const NULLABLE = new Set<keyof AssetForm>(['vehicle', 'built_year', 'max_washes', 'purchase_date', 'in_service_since', 'retire_by'])

function normalize(value: unknown) {
  if (value === undefined || value === null) return ''
  return typeof value === 'string' ? value.trim() : String(value)
}

/** Nächste Nummer für die Serienanlage: letzte Ziffernfolge +1, führende Nullen bleiben („H-09“ → „H-10“). */
export function nextNumber(value: string): string {
  const match = /^(.*?)(\d+)(\D*)$/.exec(value.trim())
  if (!match) return ''
  const [, prefix, digits, suffix] = match
  const next = String(Number(digits) + 1).padStart(digits!.length, '0')
  return `${prefix}${next}${suffix}`
}

/** Hinweis kurz vor dem MP-FEUER-Limit (ab 80 %), sonst leer. */
export function limitHint(key: keyof AssetForm, value: string | null | undefined): string {
  const limit = MPF_LIMITS[key]
  const length = (value ?? '').length
  if (!limit || length < limit * 0.8) return ''
  return `${length}/${limit}`
}

/** Geräte & PSA: Einzelstücke mit Prüfpflicht (getrennt von der Kleiderkammer). */

import type { ContactRef } from './contacts'

export type EquipmentKind = 'psa' | 'device' | 'vehicle'
export type AssetStatus = 'ready' | 'defect' | 'workshop' | 'retired'
export type DueBucket = 'overdue' | '7' | '30' | '90' | 'later'
export type InspectionResult = 'planned' | 'passed' | 'failed'
export type DueGroupBy = 'due' | 'location' | 'member' | 'group' | 'type'

export interface EquipmentGroup {
  id: number
  code: string
  name: string
  kind: EquipmentKind
  kind_display: string
  sort_order?: number
  asset_count: number | null
}

export interface PersonRef { id: number; name: string }
export interface VehicleRef { id: number; name: string; number: string; plate: string }

export interface NextDue { date: string; title: string; bucket: DueBucket }

export interface Asset {
  id: number
  group: EquipmentGroup
  department: number | null
  article?: number | null
  /** Set (Bundle), zu dem das Stück gehört */
  bundle?: { id: number; name: string; count: number } | null
  number: string
  name: string
  model: string
  category: string
  manufacturer: string
  serial_number: string
  size: string
  barcode: string
  inventory_number: string
  plate: string
  status: AssetStatus
  status_display: string
  status_note: string
  condition: string
  location: string
  vehicle: VehicleRef | null
  compartment: string
  member: PersonRef | null
  assigned_since: string | null
  retire_by: string | null
  retired_at: string | null
  retired_reason: string
  wash_count: number | null
  max_washes: number | null
  notes: string
  place_label: string
  next_due: NextDue | null
}

export interface Schedule {
  id: number
  code: string
  title: string
  due_date: string
  bucket: DueBucket
  last_date: string | null
  last_result: InspectionResult | ''
  interval: string
}

export interface Inspection {
  id: number
  kind: 'inspection' | 'cleaning' | 'repair'
  kind_display: string
  code: string
  title: string
  date: string
  result: InspectionResult
  result_display: string
  valid_until: string | null
  performed_by: string
  place: string
  place_contact?: ContactRef | null
  notes: string
  measurements?: Measurement[]
  report?: { id: number; name: string } | null
  attachment_count?: number
}

/** Dokument an einer Prüfung oder einem Stück. */
export interface FileRow { id: number; name: string; description: string; size: number | null; mime: string; uploaded_at: string; from_mpf: boolean; version?: number }

export interface InspectionDetail extends Inspection {
  asset: { id: number; name: string; group: string }
  attachments: FileRow[]
  may_attach: boolean
}

/** One check point of an inspection template (MPF PAR_PRUEF_WERTE_L2). */
export interface ChecklistPoint {
  position: number
  label: string
  kind: 'numeric' | 'boolean' | 'text'
  unit?: string | null
  min?: string | null
  max?: string | null
  decimals?: number | null
}

export interface Measurement extends ChecklistPoint {
  value: string | boolean | null
  /** true = in range / yes, false = out of range / no, null = not judged */
  ok: boolean | null
}

/** Prüfart in der Stammdatenpflege (mit Nutzung). */
export interface InspectionTypeRecord {
  id: number
  group: string
  code: string
  name: string
  kind: 'inspection' | 'cleaning' | 'repair'
  interval_value: number | null
  interval_unit: '' | 'day' | 'week' | 'month' | 'year'
  interval: string
  checklist: ChecklistPoint[]
  /** Nur für diese Artikel geeignet (leer = alle Artikel der Gerätegruppe). */
  articles?: number[]
  used_assets: number
  used_inspections: number
}

export interface InspectionTypeOption {
  id: number
  code: string
  name: string
  kind: 'inspection' | 'cleaning' | 'repair'
  interval: string
  checklist: ChecklistPoint[]
  due_date: string | null
}

export interface InspectPayload {
  type: number
  date: string
  result: 'passed' | 'failed'
  place?: string
  notes?: string
  values?: Record<string, string | boolean>
  mark_defect?: boolean
}

export interface VehicleFieldSpec { key: string; label: string; kind: 'text' | 'int' | 'decimal' | 'date'; max_length: number | null; section: string }

export interface AllocationLogEntry {
  id: number
  date: string | null
  kind: 'assign' | 'return' | 'other'
  category: string
  text: string
  info: string
  hdz: string
}

export interface AssetDetail extends Asset {
  details?: Record<string, string | number>
  has_fuel_pin?: boolean
  vehicle_fields?: VehicleFieldSpec[]
  built_year: number | null
  purchase_date: string | null
  in_service_since: string | null
  barcode2: string
  schedules: Schedule[]
  inspections: Inspection[]
  /** Zuteilungsprotokoll aus MPF (<G>_PROTO), neueste zuerst. */
  allocation_log?: AllocationLogEntry[]
  manufacturer_contact?: ContactRef | null
  supplier_contact?: ContactRef | null
  loaded_count: number
  /** What the signed-in person may do with this piece (department and equipment-group rights). */
  may?: { change: boolean; inspect: boolean }
  updated_at: string
}

export interface DueSection { key: string; label: string; count: number }

export interface DueRow {
  id: number
  code: string
  title: string
  due_date: string
  bucket: DueBucket
  last_date: string | null
  last_result: InspectionResult | ''
  section: DueSection
  asset: {
    id: number
    name: string
    number: string
    size: string
    barcode: string
    group: { code: string; name: string }
    status: AssetStatus
    status_display: string
    member: PersonRef | null
    vehicle: VehicleRef | null
    compartment: string
    location: string
    place_label: string
  }
}

export interface FacetOption { value: string; label: string; count: number }

export interface DueSummary {
  today: string
  total: number
  kpis: { key: DueBucket; label: string; count: number }[]
  sections: DueSection[]
  facets: { group: FacetOption[]; type: FacetOption[]; status: FacetOption[] }
}

export interface DueFilters {
  bucket?: DueBucket | ''
  group?: string
  type?: string[]
  status?: string
  q?: string
  group_by?: DueGroupBy
  member?: number
  ids?: string
  /** Prüfliste einer Werkstatt: nur ihre Stücke */
  workshop?: number
}

/** Bereich Geräte & PSA – Übersicht. Zähler ``null`` = kein Recht, Prüffristen zu sehen. */
export interface EquipmentOverview {
  today: string
  total: number
  can_see_dues: boolean
  todos: { key: 'overdue' | '7' | 'after_use' | 'broken' | 'retire'; count: number | null; hint_count?: number | null }[]
  groups: {
    code: string
    name: string
    kind: EquipmentKind
    kind_display: string
    total: number
    defect: number
    workshop: number
    overdue: number | null
    due30: number | null
  }[]
  vehicles: VehicleRow[]
  recent: { at: string; kind: 'inspection' | 'created' | 'retired'; result?: InspectionResult; asset: { id: number; name: string }; text: string; by: string }[]
}

export interface VehicleRow {
  id: number
  name: string
  number: string
  plate: string
  model: string
  status: AssetStatus
  status_display: string
  loaded: number
  overdue: number
  due30: number
  last_load_check: string | null
  /** Bei der Beladungskontrolle vermisst */
  missing: AssetRef[]
  /** Defekt oder in der Werkstatt */
  in_workshop: AssetRef[]
}

/** Ein Stück im Erfassungsdialog (mehrere Prüfungen / Prüfbericht) mit den Prüfarten seiner Gruppe. */
export interface BatchAsset {
  id: number
  name: string
  number: string
  barcode: string
  size: string
  group: { code: string; name: string }
  place_label: string
  status: AssetStatus
  types: { id: number; code: string; name: string; kind?: 'inspection' | 'cleaning' | 'repair'; checklist: ChecklistPoint[]; due_date: string | null; overdue: boolean }[]
}

export interface BatchEntry {
  asset: BatchAsset
  include: boolean
  typeId: number | null
  result: 'passed' | 'failed'
  notes: string
  /** Aus dem Prüfbericht: erkannter Code und die Zeile, in der er stand */
  code?: string
  line?: string
  /** Kurzfassung der Ergebnisse im Bericht, z. B. „14× i.O, 2× ausgeführt“ */
  summary?: string
  /** Träger laut JF Manager, der im Bericht nicht vorkommt */
  holderMismatch?: string
  /** Zusätzlich mit erfassen (z. B. Wäsche aus demselben Bericht) */
  alsoTypeId?: number | null
  alsoInclude?: boolean
}

export interface ReportMatch {
  code: string
  line: string
  suggest_failed: boolean
  limited?: boolean
  summary?: string
  holder_mismatch?: string
  suggested_type?: number | null
  also_type?: number | null
  asset: BatchAsset
}

export interface ReportScan {
  id: number
  name: string
  has_text: boolean
  report_date: string | null
  duplicate_of?: { name: string; uploaded_at: string; count: number } | null
  matches: ReportMatch[]
  unknown: { code: string; line: string }[]
}

export interface BatchResult {
  results: { asset: number; status: 'recorded' | 'error'; error?: string; inspection?: number }[]
  recorded: number
}

export interface StockFacets {
  total: number
  group: FacetOption[]
  status: FacetOption[]
  place: FacetOption[]
  room: FacetOption[]
}

export type TreeMode = 'article' | 'room' | 'vehicle'
/** Knoten des Bestandsbaums; ``filter`` sind die Listenparameter für genau seine Stücke. */
export interface TreeNode {
  key: string
  label: string
  kind: 'group' | 'article' | 'name' | 'size' | 'room' | 'vehicle' | 'compartment'
  count: number
  due: number
  overdue: number
  filter: Record<string, string>
  children: TreeNode[]
}

/** Artikel: Basisdaten vieler Stücke (nur im JF Manager; wird in die Stücke geschrieben). */
export interface Article {
  id: number
  group: string
  group_name: string
  name: string
  model: string
  manufacturer: string
  category: string
  description: string
  max_washes: number | null
  retire_after_years: number | null
  /** Artikelbild: eines der Dokumente am Artikel. */
  image_id?: number | null
  count: number
}
export interface ArticleSuggestion {
  key: string
  group: { id: number; code: string; name: string }
  name: string
  model: string
  manufacturer: string
  category: string
  count: number
  sizes: string[]
  assets: number[]
}

/** Set (Bundle): Stücke, die zusammen ausgegeben und geprüft werden. */
export interface AssetSetData { id: number; name: string; barcode: string; notes: string; members: Asset[] }

// --- Werkstätten ---
export interface WorkshopStation {
  id?: number
  name: string
  sort_order?: number
  auto_due_days: number | null
  asset_status: '' | AssetStatus
  is_done: boolean
  open?: number
  overdue?: number
}
export interface Workshop {
  id: number
  name: string
  description: string
  icon: string
  sort_order: number
  groups: string[]
  articles: number[]
  stations: WorkshopStation[]
  assets?: number
}
export interface WorkOrder {
  id: number
  workshop: number
  station: number
  asset: { id: number; name: string; number: string; group: string; model: string; size: string; status: AssetStatus; status_display: string; place_label: string; vehicle: AssetRef | null; compartment: string }
  source: 'manual' | 'due' | 'return' | 'defect' | 'missing' | 'recall'
  source_display: string
  title: string
  notes: string
  inspection_code: string
  /** Termin der Werkstatt, frei wählbar */
  planned_for: string | null
  /** Frist der Prüfung; nur bei Prüfaufträgen */
  due_date: string | null
  position: number
  created_at: string
  moved_at: string
  closed_at: string | null
  /** Ersatzstück auf dem Platz des Originals, bis zurückgetauscht wird */
  replacement: AssetRef | null
  origin_vehicle: AssetRef | null
  origin_compartment: string
  swapped_back_at: string | null
}
export interface AssetRef { id: number; name: string; number: string }
/** Aufträge, die zusammengehören: ein Rücklauf, ein Rückruf oder dieselbe Prüfung für mehrere Stücke. */
export interface WorkPackage {
  key: string
  workshop: { id: number; name: string }
  source: WorkOrder['source']
  title: string
  article: string
  planned_for: string | null
  due_date: string | null
  inspection_code: string
  orders: WorkOrder[]
}
export interface CylinderFill { id: number; asset: number; filled_at: string; pressure: number; filled_by: string; visual_ok: boolean; notes: string }
export interface WorkshopBoard {
  workshop: Workshop
  today: string
  may_manage: boolean
  columns: { station: WorkshopStation & { id: number }; orders: WorkOrder[] }[]
}
export interface VehicleLogEntry {
  id: number
  vehicle: number
  kind: VehicleLogKind
  kind_display: string
  date: string
  time_from: string | null
  time_to: string | null
  /** Anlass (Fahrt), Bezeichnung (Betriebsstunden) bzw. der Mangel */
  purpose: string
  /** Kategorie bzw. Mangelart */
  category: string
  /** Fahrer/in bzw. wer den Mangel gemeldet hat */
  driver: string
  origin: string
  destination: string
  km_start: number | null
  km_end: number | null
  liters: string | null
  cost: string | null
  fuel_type: string
  place: string
  receipt: string
  hours_start: string | null
  hours: string | null
  responsible: string
  due_date: string | null
  urgent: boolean
  state_text: string
  resolved: boolean
  notes: string
  created_at: string
  updated_at: string
}
export type VehicleLogKind = 'trip' | 'fuel' | 'hours' | 'defect'

/** Lagerplatz (Stammdaten); am Stück steht der Name als Standort. */
/** Lagerplatz = Lagerort der Inventarverwaltung; ``name`` ist die Bezeichnung am Stück (MPF-Standort, max. 30). */
export interface StorageRoom { id: number; name: string; path: string; count: number }
export interface StorageRoomList { rooms: StorageRoom[]; unlisted: { name: string; count: number }[]; may_manage: boolean }

export interface Paginated<T> { count: number; next: string | null; previous: string | null; results: T[] }

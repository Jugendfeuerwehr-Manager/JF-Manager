export interface AssetRef { id: number; name: string; number: string; plate: string }
export type OperationPlace = 'vehicle' | 'station' | 'control' | 'scene'

export interface OperationPerson {
  id: number
  /** null: former member, only the name is left */
  member: number | null
  member_name: string
  place: OperationPlace
  vehicle: number | null
  vehicle_ref: AssetRef | null
  seat: string
  seat_label: string
  task: string
  started_at: string | null
  ended_at: string | null
  respiratory: boolean
  breathing_apparatus: number | null
  apparatus_ref: AssetRef | null
  mask: number | null
  mask_ref: AssetRef | null
  respiratory_minutes: number | null
  pressure_start: number | null
  pressure_end: number | null
  confirmed_at: string | null
  notes: string
}

export interface OperationVehicleTimes {
  departed_at: string | null
  arrived_at: string | null
  left_at: string | null
  returned_at: string | null
  kilometres: string | null
}

export interface VehicleLine extends OperationVehicleTimes {
  id: number
  vehicle: number
  vehicle_ref: AssetRef
  notes: string
}

export type ReportStatus = 'draft' | 'submitted'

export interface OperationVehicle extends VehicleLine {
  people_count: number
  respiratory_count: number
  report_status: ReportStatus | 'none'
  report_submitted_at: string | null
  may_remind: boolean
}

export interface OperationEquipment { id: number; asset: number; asset_ref: AssetRef; quantity: string; check_requested: boolean; notes: string }
export interface OperationUnit { id: number; name: string; leaders: number; crew: number; respiratory: number; notes: string }
export interface DiaryEntry { id: number; at: string; sender: string; recipient: string; message: string }

export interface OperationListRow {
  id: number
  department: number
  number: string
  keyword: string
  kind: string
  alarm_at: string
  city: string
  street: string
  status: 'open' | 'finalized'
  people_count: number
}

export interface Operation extends OperationListRow {
  category: string
  alarmed_by: string
  leader: string
  leader_member: number | null
  leader_name: string
  emergency_call_at: string | null
  ended_at: string | null
  place_object: string
  postal_code: string
  district: string
  place_note: string
  situation: string
  cause: string
  course: string
  weather: string
  report: string
  rescued_people: number | null
  injured_people: number | null
  dead_people: number | null
  rescued_animals: number | null
  notes: string
  finalized_at: string | null
  vehicles: OperationVehicle[]
  people: OperationPerson[]
  equipment: OperationEquipment[]
  units: OperationUnit[]
  diary: DiaryEntry[]
  changes: { at: string; reason: string; fields: string[] }[]
  may: { change: boolean; finalize: boolean; vehicle_report: boolean }
  checks_requested?: number
}

export type OperationLine = 'people' | 'vehicles' | 'equipment' | 'units'

/** `row` counts from the front; `respiratory` marks a seat with a breathing apparatus. */
export interface Seat { key: string; label: string; row: number; respiratory: boolean }
export interface SeatPlan { id: number; department: number | null; name: string; seats: Seat[]; vehicle_count: number; updated_at: string }
export interface SeatPlanInput { id?: number; department: number | null; name: string; seats: Seat[] }
export interface SeatPlanVehicle { id: number; name: string; number: string; department: number | null; plan: number | null; seat_count: number }
export interface SeatPlanOptions {
  presets: { key: string; name: string; seats: Seat[] }[]
  departments: { id: number; name: string }[]
  organization: boolean
  vehicles: SeatPlanVehicle[]
}

export interface ConfirmationPerson {
  member: number
  name: string
  started_at: string
  /** null: the operation has no end yet */
  ended_at: string | null
  has_email: boolean
  last: { status: 'pending' | 'sending' | 'sent' | 'failed'; error: string; created_at: string; sent_at: string | null } | null
}
export interface ConfirmationOptions {
  extra_minutes: number
  pdf_available: boolean
  templates: { id: number; name: string }[]
  people: ConfirmationPerson[]
}
export interface ConfirmationRequest {
  people: { member: number; started_at?: string; ended_at?: string }[]
  extra_minutes: number
  /** null: the template that comes with the application */
  template: number | null
}

export interface CrewCandidate { id: number; name: string; department: string; on_vehicle: string; may_drive: boolean | null; respiratory_ready: boolean | null }
export interface CrewCandidates { other_departments: boolean; licence: string; results: CrewCandidate[] }

// --- Reports ---------------------------------------------------------------------------------------------

export type ReportKind = 'vehicle' | 'total'
export type ReportElementType = 'choice' | 'multi' | 'yesno' | 'number' | 'text' | 'heading' | 'hint'
export type ReportAnswer = string | number | string[]
export type ReportAnswers = Record<string, ReportAnswer>

export interface ReportElement {
  id: string
  type: ReportElementType
  label: string
  key?: string
  required?: boolean
  options?: string[]
  unit?: string
  step?: number
  target?: string
  visible_if?: { field: string; equals: string } | null
}
export interface ReportSchema { elements: ReportElement[] }

interface ReportBase {
  id: number | null
  status: ReportStatus
  revision: number
  author_name: string
  submitted_at: string | null
  template_name: string
  schema: ReportSchema
  answers: ReportAnswers
  text: string
}

export interface TotalReport extends ReportBase {
  kind: 'total'
  current_kind: string
  kinds: string[]
  text_blocks: { id: number; title: string; text: string; suggested: boolean }[]
  suggestion: string
}

export interface ReportProblem { asset: number | null; missing: boolean; text: string; done?: boolean }
export interface CrewEntry { seat: string; member: number; switched?: boolean }
export interface RespiratoryEntry {
  member: number
  breathing_apparatus: number | null
  mask: number | null
  pressure_start: number | null
  pressure_end: number | null
  respiratory_minutes: number | null
}
export interface LoadItem extends AssetRef { compartment: string; respiratory: boolean }

export interface VehicleReport extends ReportBase {
  kind: 'vehicle'
  problems: ReportProblem[]
  operation: { id: number; keyword: string; alarm_at: string; place: string; locked: boolean }
  line: VehicleLine
  seats: Seat[]
  people: OperationPerson[]
  load: LoadItem[]
  respiratory_assets: AssetRef[]
  equipment: number[]
  extra_equipment: AssetRef[]
  missing: number[]
}

/** The parts of a vehicle report; only changed parts are sent. */
export interface VehicleReportDraft {
  crew: CrewEntry[]
  times: OperationVehicleTimes
  respiratory: RespiratoryEntry[]
  equipment: number[]
  problems: ReportProblem[]
  answers: ReportAnswers
  text: string
}
export type VehicleReportPatch = Partial<VehicleReportDraft> & { revision?: number; reason?: string }

export interface ReportTemplate {
  id: number
  department: number | null
  kind: ReportKind
  name: string
  keywords: string[]
  is_default: boolean
  draft: ReportSchema
  archived: boolean
  version: number | null
  has_changes: boolean
  problems: { path: string; message: string }[]
}
export interface ReportTextBlock {
  id: number
  department: number | null
  title: string
  text: string
  kinds: string[]
  in_suggestion: boolean
  sort_order: number
}
export interface ReportTemplateOptions {
  targets: { key: string; label: string; numeric: boolean }[]
  departments: { id: number; name: string }[]
  organization: boolean
  placeholders: Record<string, string>
}

export interface OperationStatistics {
  year: number
  operations: number
  person_hours: number
  respiratory_uses: number
  people_rescued: number
  kinds: { kind: string; count: number; person_hours: number }[]
  months: { month: number; count: number }[]
}

export interface Briefing {
  id?: number
  department: number | null
  number: string
  title: string
  kind: string
  topic: string
  starts_at: string
  ends_at: string | null
  repeat_on: string | null
  leader: string
  place: string
  report: string
  participants?: { id: number; member: number; member_name: string; attended: boolean; answer: '' | 'yes' | 'no'; answer_text: string; answered_at: string | null }[]
  materials?: AssetRef[]
  member_ids?: number[]
  asset_ids?: number[]
}

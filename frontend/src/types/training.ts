import type { NewServiceAudienceInput } from './staffAudience'
// ─── Shared ──────────────────────────────────────────────────────────────────

export interface GroupMini {
  id: number
  name: string
}

export interface TrainingMedia {
  id: number
  url: string
  original_filename: string
  created_at: string
}

export interface BlockAttachment {
  id: number
  name: string
  description: string
  file_url: string | null
  mime_type: string | null
  file_size: number | null
  uploaded_at: string
}

// ─── Library Block Category & Tag ────────────────────────────────────────────

export interface LibraryBlockCategory {
  id: number
  name: string
  color: string
  icon: string
}

export interface LibraryBlockTag {
  id: number
  name: string
}

// ─── Library Block ────────────────────────────────────────────────────────────

export interface LibraryBlockList {
  id: number
  export_uuid: string
  title: string
  description: string
  default_duration_minutes: number
  category: number | null
  category_name: string | null
  category_color: string | null
  tags: LibraryBlockTag[]
  color: string
  is_public: boolean
  source_instance_url: string
  created_at: string
  usage_count: number
  last_used_date: string | null
  media_count: number
  material_count: number
}

export interface LibraryBlockDetail {
  id: number
  export_uuid: string
  title: string
  description: string
  content: string
  learning_objective: string
  safety_notes: string
  materials: BlockMaterial[]
  default_duration_minutes: number
  category: LibraryBlockCategory | null
  category_id?: number | null
  tags: LibraryBlockTag[]
  tag_ids?: number[]
  color: string
  nextcloud_folder_url: string
  is_public: boolean
  source_instance_url: string
  created_by: number | null
  created_at: string
  updated_at: string
  media: TrainingMedia[]
  usage_count: number
  last_used_date: string | null
  /** Global library editors, or the author with the right from a department role. */
  can_edit: boolean
}

export interface LibraryBlockCreate {
  title: string
  description?: string
  content?: string
  learning_objective?: string
  safety_notes?: string
  materials?: BlockMaterial[]
  default_duration_minutes?: number
  category_id?: number | null
  tag_ids?: number[]
  color?: string
  nextcloud_folder_url?: string
  is_public?: boolean
}

export type LibraryBlockUpdate = Partial<LibraryBlockCreate>

/** Duration buckets of the library filter: ≤15, 16–30, 31–60, >60 minutes. */
export type LibraryDurationBucket = 'short' | 'medium' | 'long' | 'xlong'
export type LibraryUsageFilter = 'unused' | 'stale'
export type LibraryOriginFilter = 'own' | 'imported'
export type LibraryOrdering = 'title' | '-last_used_date' | '-usage_count' | '-created_at' | 'default_duration_minutes'

/** Library search: values of one facet are OR-ed, facets are AND-ed (backend LibraryBlockFilter). */
export interface LibraryQuery {
  search?: string
  category?: number | null
  tag?: number[]
  duration?: LibraryDurationBucket[]
  usage?: LibraryUsageFilter[]
  origin?: LibraryOriginFilter[]
  ordering?: LibraryOrdering
  limit?: number
  offset?: number
}

/** Hit counts per facet value; each group is counted without its own filter. */
export interface LibraryFacets {
  total: number
  categories: Record<string, number>
  tags: Record<string, number>
  duration: Record<LibraryDurationBucket, number>
  usage: Record<LibraryUsageFilter, number>
  origin: Record<LibraryOriginFilter, number>
  /** What the page may offer; the backend still decides every request. */
  rights: { create: boolean; manage: boolean; delete: boolean }
}

// Federation export/import
export interface LibraryBlockExportPackage {
  jf_manager_version: '1.0'
  export_date: string
  source_instance: string
  blocks: LibraryBlockExportItem[]
}

export interface LibraryBlockExportItem {
  export_uuid: string
  title: string
  description: string
  content: string
  default_duration_minutes: number
  category: string | null
  tags: string[]
  color: string
  nextcloud_folder_url: string
}

export interface LibraryImportResult {
  created: number
  updated: number
  errors: Array<{ block: string; error: string }>
}

// Lightweight session info returned by the library block usages endpoint
export interface LibraryBlockUsageSession {
  id: number
  title: string
  date: string
  start_time: string
  end_time: string
  location: string
  group_count: number
  groups: GroupMini[]
  block_count: number
}

// ─── Training Block ───────────────────────────────────────────────────────────

export type BlockKind = 'block' | 'station' | 'transition' | 'break' | 'free'

export const BLOCK_KIND_LABELS: Record<BlockKind, string> = {
  block: 'Baustein',
  station: 'Station',
  transition: 'Wechsel',
  break: 'Pause',
  free: 'Freie Runde',
}

export interface InstructorMini {
  id: number
  name: string
}

// Planned material need: inventory item/variant or free text. Never books stock.
export interface BlockMaterial {
  id?: number
  item: number | null
  variant: number | null
  quantity: number
  label: string
}

/** Content fields that library blocks and planned blocks share (one form: BlockFormFields). */
export interface BlockFormValue {
  title: string
  content: string
  duration_minutes: number
  color: string
  nextcloud_folder_url: string
  learning_objective: string
  safety_notes: string
  materials: BlockMaterial[]
}

export interface MaterialOption {
  id: number
  name: string
  unit: string
  variants: Array<{ id: number; label: string }>
}

export interface TrainingBlock {
  id: number
  title: string
  content: string
  session: number
  kind?: BlockKind
  location?: string
  learning_objective?: string
  safety_notes?: string
  /** Rotation: blocks of the same station share this key and are edited together. */
  station_key?: string | null
  instructors?: InstructorMini[]
  materials?: BlockMaterial[]
  groups: GroupMini[]
  library_block: number | null
  library_block_title: string | null
  duration_minutes: number
  start_offset_minutes: number
  position_order: number
  color: string
  nextcloud_folder_url: string
  created_at: string
  updated_at: string
  media: TrainingMedia[]
  attachments: BlockAttachment[]
}

export interface TrainingBlockCreate {
  title: string
  content?: string
  session: number
  kind?: BlockKind
  location?: string
  learning_objective?: string
  safety_notes?: string
  /** Rotation: blocks of the same station share this key and are edited together. */
  station_key?: string | null
  instructor_ids?: number[]
  materials?: BlockMaterial[]
  group_ids?: number[]
  library_block?: number | null
  duration_minutes?: number
  start_offset_minutes?: number
  position_order?: number
  color?: string
  nextcloud_folder_url?: string
}

export interface TrainingBlockMove {
  start_offset_minutes?: number
  position_order?: number
  duration_minutes?: number
  groups?: number[]
}

// ─── Training Session ─────────────────────────────────────────────────────────

export type TrainingStatus = 'draft' | 'published' | 'completed' | 'cancelled'

export type RecurrenceFrequency = 'WEEKLY' | 'BIWEEKLY' | 'MONTHLY'

export interface RecurrenceRule {
  frequency: RecurrenceFrequency
  end_date: string // ISO date string
}

export interface TrainingSessionList {
  /** A course: whoever passes receives this qualification. */
  awards_type?: number | null
  awards_type_name?: string | null
  /** Hidden from everybody but selected staff and planners (issue #57). */
  restricted?: boolean
  status: TrainingStatus
  id: number
  title: string
  date: string
  start_time: string
  end_time: string
  location: string
  group_count: number
  groups: GroupMini[]
  block_count: number
  department: number | null
  linked_service_id: number | null
  linked_service_start: string | null
  requires_service_confirmation: boolean
  can_manage_plan: boolean
  series_parent: number | null
  series_uuid: string | null
  original_date: string | null
  recurrence_rule: RecurrenceRule | null
}

export interface PlanWarning {
  code: 'group' | 'instructor' | 'location' | 'material'
  message: string
  blocks: string[]
  other_session: { id: number; title: string } | null
}

export interface TrainingSessionDetail {
  /** A course: whoever passes receives this qualification. */
  awards_type?: number | null
  awards_type_name?: string | null
  /** Hidden from everybody but selected staff and planners (issue #57). */
  restricted?: boolean
  status: TrainingStatus
  publish_justification?: string
  publish_warnings?: string[]
  id: number
  revision: number
  title: string
  description: string
  date: string
  start_time: string
  end_time: string
  location: string
  notes: string
  groups: GroupMini[]
  group_ids?: number[]
  blocks: TrainingBlock[]
  department: number | null
  linked_service_id: number | null
  linked_service_start: string | null
  requires_service_confirmation: boolean
  can_manage_plan: boolean
  series_parent: number | null
  series_uuid: string | null
  original_date: string | null
  recurrence_rule: RecurrenceRule | null
  created_by: number | null
  created_by_name: string | null
  created_at: string
  updated_at: string
}

export interface TrainingSessionCreate extends NewServiceAudienceInput {
  status?: TrainingStatus
  publish_justification?: string
  confirm_service_change?: boolean
  title: string
  description?: string
  date: string
  start_time: string
  end_time: string
  location?: string
  notes?: string
  group_ids?: number[]
  department?: number | null
  recurrence_rule?: RecurrenceRule | null
  awards_type?: number | null
}

export type TrainingSessionUpdate = Partial<TrainingSessionCreate>

export interface TrainingSessionHandout {
  revision: number
  status: TrainingStatus
  id: number
  title: string
  description: string
  date: string
  start_time: string
  end_time: string
  location: string
  notes: string
  groups: GroupMini[]
  blocks: TrainingBlock[]
  updated_at?: string
}

// ─── Planner ui state ────────────────────────────────────────────────────────

export interface PlannerBlock extends TrainingBlock {
  // computed in planner store
  groupIds: number[]
  allGroups: boolean // true when groups is empty
}

export interface GenerateSeriesResult {
  created: number
  session_ids: number[]
}

export type SeriesOccurrenceAction = 'new' | 'preserved' | 'skipped' | 'conflict'

export interface SeriesOccurrence {
  date: string
  action: SeriesOccurrenceAction
  session_id: number | null
  actual_date: string | null
  reason: string
  warnings: string[]
}

// Complete, bounded preview; the token binds generation to exactly this state.
export interface SeriesPreview {
  series_id: string | null
  root_id: number
  root_revision: number
  frequency: RecurrenceFrequency
  anchor_date: string
  window_start: string
  window_end: string
  preview_token: string
  occurrences: SeriesOccurrence[]
  counts: Record<SeriesOccurrenceAction, number>
}

export type PropagationAction = 'update' | 'unchanged' | 'deviating' | 'history' | 'conflict'

export interface PropagationRow {
  session_id: number | null
  date: string
  original_date: string
  title: string
  status: TrainingStatus
  action: PropagationAction
  reason: string
  changes: string[]
  overridable: boolean
}

// 'This and following': applies the saved state of one occurrence to later ones.
export interface PropagationPreview {
  source_id: number
  source_revision: number
  preview_token: string
  occurrences: PropagationRow[]
  counts: Record<PropagationAction, number>
}

// Whole-exercise template with its own copies of content, images and attachments.
export interface TrainingTemplate {
  id: number
  title: string
  description: string
  start_time: string
  end_time: string
  location: string
  department: number | null
  groups: GroupMini[]
  block_count: number
  source_session: number | null
  created_by_name: string | null
  created_at: string
  updated_at: string
}

export interface TrainingTemplateBlock {
  id: number
  title: string
  content: string
  groups: GroupMini[]
  duration_minutes: number
  start_offset_minutes: number
  position_order: number
  color: string
}

export interface TrainingTemplateDetail extends TrainingTemplate {
  notes: string
  blocks: TrainingTemplateBlock[]
}

export interface SeriesWindow {
  window_start?: string
  window_end?: string
}

// ─── Paginated responses ─────────────────────────────────────────────────────

export interface PaginatedResponse<T> {
  count: number
  next: string | null
  previous: string | null
  results: T[]
}

// A complete writable snapshot; existing block IDs retain their media/attachments.
export interface TrainingPlanDraft {
  expected_revision: number
  session: TrainingSessionCreate
  blocks: Array<TrainingBlockCreate & { id?: number }>
}

// ─── Follow-up (TRAIN-04.3) ───────────────────────────────────────────────────

export interface TrainingDebrief {
  actual_start: string | null
  actual_end: string | null
  actual_minutes: number | null
  reflection: string
  improvements: string
  revision: number
  updated_by_name: string | null
  updated_at: string | null
  planned_minutes: number
  session_status: TrainingStatus
  session_revision: number
}

export interface TrainingDebriefInput {
  expected_revision: number
  actual_start: string | null
  actual_end: string | null
  reflection: string
  improvements: string
  complete?: boolean
}

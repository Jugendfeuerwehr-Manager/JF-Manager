import type { PaginatedResponse } from './inventory'

export type { PaginatedResponse }

export type StockCountStatus = 'open' | 'booked' | 'cancelled'
export type ReviewStatus = 'open' | 'confirmed' | 'recount'
export type Resolution = '' | 'adjust' | 'discard' | 'loan' | 'move'
export type DiscardReason = 'LOST' | 'DAMAGED' | 'WORN_OUT' | 'STOLEN' | 'OTHER'

export interface StockCount {
  id: number
  title: string
  department: number | null
  department_name: string | null
  status: StockCountStatus
  blind: boolean
  note: string
  created_at: string
  created_by_name: string | null
  closed_at: string | null
  closed_by_name: string | null
}

export interface Activity {
  by: string | null
  at: string
  active: boolean
}

export interface StockCountArea {
  id: number
  location: number
  location_name: string
  parent_name: string | null
  assigned_to: number | null
  assigned_to_name: string | null
  completed_at: string | null
  positions: number
  counted: number
  deviations: number
  activity: Activity | null
}

export interface StockCountSummary {
  positions: number
  counted: number
  deviations: number
  recount: number
  locations: number
  // Only for people who may review and book:
  matching?: number
  all_deviations?: number
  unresolved?: number
  shortage?: number
  surplus?: number
  blockers?: string[]
}

export interface StockCountDetail extends StockCount {
  summary: StockCountSummary
  areas: StockCountArea[]
  can_count: boolean
  can_book: boolean
  /** Administrators may delete a count that was never booked. */
  can_delete: boolean
  single_location: boolean
}

export interface StockCountCreate {
  title: string
  department: number | null
  blind: boolean
  note?: string
  location_ids?: number[]
}

export interface Suggestion {
  kind: 'move' | 'history'
  text: string
  resolution?: Resolution
  location?: number
}

export interface StockCountPosition {
  key: string
  line: number | null
  location: number
  location_name: string
  item: number
  item_name: string
  item_variant: number | null
  variant_label: string
  category_name: string
  counted: number | null
  expected: number | null
  difference: number | null
  revealed: boolean
  counted_by_name: string | null
  counted_at: string | null
  review_status: ReviewStatus
  resolution: Resolution
  discard_reason: DiscardReason | ''
  resolution_member: number | null
  resolution_member_name: string | null
  resolution_location: number | null
  resolution_location_name: string | null
  resolution_note: string
  suggestions: Suggestion[]
}

export interface PositionParams {
  location?: number
  item?: number
  reveal?: '1'
  state?: 'deviation' | 'open' | 'resolved'
  limit?: number
}

export interface StockCountArticle {
  item: number
  name: string
  category_name: string
  is_variant_parent: boolean
  sizes: number
  sizes_counted: number
  locations: number
  assigned_to: number | null
  assigned_to_name: string | null
  completed_at: string | null
  activity: Activity | null
}

export interface CatalogVariant {
  id: number
  label: string
}

export interface CatalogArticle {
  item: number
  name: string
  category_name: string
  is_variant_parent: boolean
  variants: CatalogVariant[]
}

export interface RecordStep {
  location: number
  item?: number | null
  item_variant?: number | null
  delta?: number | null
  quantity?: number | null
  key: string
}

export interface RecordedLine {
  id: number
  location: number
  item: number | null
  item_variant: number | null
  counted: number | null
  counted_at: string | null
  review_status: ReviewStatus
  resolution: Resolution
}

export interface LookupResult {
  code: string
  location: { area: number; location: number; name: string } | null
  results: { item: number; item_variant: number | null; label: string; is_variant_parent: boolean }[]
}

export interface ResolvePayload {
  resolution: Resolution
  discard_reason?: DiscardReason | ''
  member?: number | null
  location?: number | null
  note?: string
}

export interface LocationLabel {
  location: number
  name: string
  path: string
  code: string
}

export const DISCARD_REASON_LABELS: Record<DiscardReason, string> = {
  LOST: 'Verloren',
  DAMAGED: 'Beschädigt',
  WORN_OUT: 'Verschlissen',
  STOLEN: 'Gestohlen',
  OTHER: 'Sonstiges',
}

export const RESOLUTION_LABELS: Record<Exclude<Resolution, ''>, string> = {
  adjust: 'Inventurdifferenz',
  discard: 'Aussortieren',
  loan: 'Ausgabe an Mitglied nachbuchen',
  move: 'Umlagerung',
}

/** One size (or an article without sizes) on a counting screen. */
export interface SizeRow {
  key: string
  label: string
  value: number | null
  hint?: string
  location: number
  item: number | null
  item_variant: number | null
}

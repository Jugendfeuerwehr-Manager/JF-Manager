/**
 * TypeScript types for Inventory API
 *
 * These types match the backend serializers exactly
 */

/**
 * Django REST Framework paginated response
 */
export interface PaginatedResponse<T> {
  count: number
  next: string | null
  previous: string | null
  results: T[]
}

/**
 * Category for inventory items
 */
export interface Category {
  id: number
  name: string
  schema: Record<string, string> | null
  item_count?: number
}

export interface CategoryCreate {
  name: string
  schema?: Record<string, string> | null
}

export interface CategoryUpdate {
  name?: string
  schema?: Record<string, string> | null
}

/**
 * Item variant (e.g., Hose Gr. 164, Hose Gr. 176)
 */
export interface ItemVariant {
  id: number
  parent_item: number
  parent_item_name: string
  category_id: number | null
  category_name: string | null
  sku: string
  variant_attributes: Record<string, string>
  total_stock: number
}

export interface ItemVariantCreate {
  parent_item: number
  sku?: string
  variant_attributes: Record<string, string>
}

export interface ItemVariantUpdate {
  sku?: string
  variant_attributes?: Record<string, string>
}

export interface ItemVariantBulkCreate {
  parent_item: number
  attribute: string
  values: string[]
}

export interface ItemVariantBulkCreateResult {
  created: ItemVariant[]
  skipped: string[]
}

/**
 * Inventory item (main article without variant-specific data)
 */
export interface Item {
  id: number
  name: string
  category: number | null
  category_name: string | null
  base_unit: string
  attributes: Record<string, unknown> | null
  is_variant_parent: boolean
  is_standard_item: boolean
  // Legacy fields
  size: string
  identifier1: string
  identifier2: string
  rented_by: number | null
  department: number | null
  total_stock: number
  variants: ItemVariant[]
}

export interface ItemCreate {
  name: string
  category: number
  base_unit?: string
  attributes?: Record<string, unknown> | null
  is_variant_parent?: boolean
  is_standard_item?: boolean
  size?: string
  identifier1?: string
  identifier2?: string
}

export interface ItemUpdate {
  name?: string
  category?: number
  base_unit?: string
  attributes?: Record<string, unknown> | null
  is_variant_parent?: boolean
  is_standard_item?: boolean
  size?: string
  identifier1?: string
  identifier2?: string
  rented_by?: number | null
}

/**
 * Storage location with hierarchical structure
 */
export interface StorageLocation {
  id: number
  name: string
  parent: number | null
  parent_name: string | null
  is_member: boolean
  member: number | null
  department: number | null
  /** Owner department; null for central locations of the organisation. */
  department_name?: string | null
  /** Further departments that keep and count their own material here. */
  shared_with: number[]
  shared_with_names: string[]
  full_path: string
}

export interface StorageLocationCreate {
  name: string
  parent?: number | null
  is_member?: boolean
  member?: number | null
  department?: number | null
  shared_with?: number[]
}

export interface StorageLocationUpdate {
  name?: string
  parent?: number | null
  is_member?: boolean
  member?: number | null
  department?: number | null
  shared_with?: number[]
}

/** Department a storage location can be shared with. */
export interface ShareDepartment {
  id: number
  name: string
  code: string
  color: string
}

/**
 * Stock of an item/variant at a location
 */
export interface Stock {
  id: number
  item: number | null
  item_name: string | null
  item_variant: number | null
  variant_display: string | null
  location: number
  location_name: string
  quantity: number
  category_id: number | null
  category_name: string | null
  display_name: string
}

/**
 * Transaction types
 */
export type TransactionType = 'IN' | 'OUT' | 'MOVE' | 'LOAN' | 'RETURN' | 'DISCARD'

export type DiscardReason = 'LOST' | 'DAMAGED' | 'WORN_OUT' | 'STOLEN' | 'OTHER'

export const TRANSACTION_TYPES: { value: TransactionType; label: string; icon: string; color: string }[] = [
  { value: 'IN', label: 'Eingang', icon: 'pi-arrow-down', color: 'success' },
  { value: 'OUT', label: 'Ausgang', icon: 'pi-arrow-up', color: 'warning' },
  { value: 'MOVE', label: 'Umlagerung', icon: 'pi-arrows-h', color: 'info' },
  { value: 'LOAN', label: 'Ausleihe', icon: 'pi-user', color: 'primary' },
  { value: 'RETURN', label: 'Rückgabe', icon: 'pi-replay', color: 'secondary' },
  { value: 'DISCARD', label: 'Aussortierung', icon: 'pi-trash', color: 'danger' }
]

export const DISCARD_REASONS: { value: DiscardReason; label: string; icon: string }[] = [
  { value: 'LOST', label: 'Verloren', icon: 'pi-question-circle' },
  { value: 'DAMAGED', label: 'Beschädigt', icon: 'pi-exclamation-triangle' },
  { value: 'WORN_OUT', label: 'Verschlissen', icon: 'pi-clock' },
  { value: 'STOLEN', label: 'Gestohlen', icon: 'pi-ban' },
  { value: 'OTHER', label: 'Sonstiges', icon: 'pi-ellipsis-h' }
]

/**
 * Transaction for stock changes
 */
export interface Transaction {
  id: number
  transaction_type: TransactionType
  item: number | null
  item_variant: number | null
  item_name: string
  source: number | null
  source_name: string | null
  target: number | null
  target_name: string | null
  quantity: number
  date: string
  note: string
  user: number | null
  user_username: string | null
  discard_reason: DiscardReason | null
  discard_reason_display: string | null
  former_member_name: string
}

export interface TransactionCreate {
  transaction_type: TransactionType
  item?: number | null
  item_variant?: number | null
  source?: number | null
  target?: number | null
  quantity: number
  note?: string
  discard_reason?: DiscardReason | null
}

export interface BatchLoanLine {
  item?: number | null
  item_variant?: number | null
  quantity: number
  source?: number | null
}

export interface BatchLoanCreate {
  member: number
  items: BatchLoanLine[]
  note?: string
  order_missing?: boolean
}

export interface ItemAvailability {
  item: number
  item_variant: number | null
  available: number
  issued: number
  /** null without the right to read orders */
  ordered: number | null
}

export interface ItemAvailabilityResponse {
  can_view_orders: boolean
  results: ItemAvailability[]
}

export interface ItemLookupResult {
  item: number
  item_variant: number | null
  label: string
  is_variant_parent: boolean
}

export interface ItemLookupResponse {
  code: string
  results: ItemLookupResult[]
}

export interface BatchReturnLine {
  item?: number | null
  item_variant?: number | null
  quantity: number
  /** Omitted: back to where the article was issued from. */
  target?: number
}

/** Take back several articles or part quantities from one member in one booking (UX-05.1). */
export interface BatchReturnCreate {
  member: number
  items: BatchReturnLine[]
  note?: string
}

export interface BatchReturnResponse {
  transactions: Transaction[]
  returned_quantity: number
}

export interface BatchLoanResponse {
  transactions: Transaction[]
  order: import('@/types/orders').Order | null
  missing_count: number
}

/**
 * API list parameters
 */
export interface CategoryListParams {
  search?: string
  name?: string
  limit?: number
  offset?: number
}

export interface ItemListParams {
  search?: string
  category?: number
  is_variant_parent?: boolean
  is_standard_item?: boolean
  limit?: number
  offset?: number
}

export interface ItemVariantListParams {
  search?: string
  parent_item?: number
  parent_item__category?: number
  limit?: number
  offset?: number
}

export interface StorageLocationListParams {
  search?: string
  parent?: number
  is_member?: boolean
  member?: number
  department?: number
  limit?: number
  offset?: number
}

export interface StockListParams {
  search?: string
  item?: number
  item_variant?: number
  location?: number
  limit?: number
  offset?: number
}

export interface TransactionListParams {
  search?: string
  transaction_type?: TransactionType
  item?: number
  item_variant?: number
  source?: number
  target?: number
  discard_reason?: DiscardReason
  limit?: number
  offset?: number
}

/**
 * Discard statistics response
 */
export interface DiscardStatistics {
  by_reason: {
    discard_reason: DiscardReason
    count: number
    total_quantity: number
  }[]
  by_category: {
    category: string
    count: number
    total_quantity: number
  }[]
  by_time_period: {
    last_30_days: {
      count: number
      total_quantity: number
    }
    last_6_months: {
      count: number
      total_quantity: number
    }
    all_time: {
      count: number
      total_quantity: number
    }
  }
  recent_discards: Transaction[]
}

/**
 * Stock response from item/variant/location stock endpoint
 */
export interface StockResponse {
  total: number
  rows: Stock[]
}

/**
 * Member equipment response - items loaned to a specific member
 */
export interface MemberEquipmentResponse {
  member_id: number
  member_name: string
  location_id: number | null
  equipment: Stock[]
  total_items: number
  recent_transactions: Transaction[]
}

/**
 * Member loan summary - items loaned to a specific member
 */
export interface MemberLoan {
  member_id: number
  member_name: string
  location_id: number
  items: {
    stock_id: number
    item_id: number | null
    item_name: string | null
    variant_id: number | null
    variant_display: string | null
    quantity: number
    category_name: string | null
  }[]
  total_items: number
}

/**
 * Dashboard statistics
 */
export interface InventoryStatistics {
  total_items: number
  total_variants: number
  total_categories: number
  total_locations: number
  total_stock: number
  items_on_loan: number
  recent_transactions: Transaction[]
}

/**
 * Deletion strategy options for members with linked inventory transactions
 */
export type MemberDeletionStrategy = 'unlink' | 'anonymize'

/**
 * Response returned when a member cannot be deleted directly due to linked transactions (HTTP 409)
 */
export interface MemberDeletionConflict {
  error: 'protected'
  detail: string
  transaction_count: number
  member_name: string
}

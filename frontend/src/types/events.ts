/**
 * TypeScript types for Member Events and Event Types.
 * Canonical source — import from here, not from @/types/api.
 */

export interface EventType {
  id: number
  name: string
  department: number | null
  event_count?: number
}

export interface EventTypeCreate {
  name: string
  department?: number | null
}

export interface Event {
  id: number
  member: number
  member_name: string
  type: number | null
  event_type: EventType | null
  datetime: string
  /** End of a period entry (rank, position, function); null = still current or a one-off event. */
  end_date?: string | null
  title?: string
  notes: string
  /** Name of the external system this entry is mirrored from (edit it there), else null. */
  synced_from?: string | null
  /** Who created the entry; null for entries created before this was recorded. */
  created_by_name: string | null
  created_at: string | null
}

export interface EventCreate {
  member: number
  type: number
  datetime: string
  end_date?: string | null
  title?: string
  notes?: string
}

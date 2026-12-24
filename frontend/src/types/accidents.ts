export type AccidentStatus = 'open' | 'reported' | 'closed'
export type AccidentTreatment = 'none' | 'doctor' | 'hospital'

/** List row: nothing about the injury. */
export interface AccidentRow {
  id: number
  department: number
  department_name: string
  person_name: string
  happened_at: string
  place: string
  status: AccidentStatus
  source: string
}

export interface AccidentTexts {
  description: string
  injury: string
  first_aid: string
  treatment: AccidentTreatment
  witnesses: string
}

export interface Accident extends AccidentRow, AccidentTexts {
  reported_on: string | null
  created_by_name: string
  created_at: string
  may_change: boolean
}

export interface AccidentInput extends AccidentTexts {
  department: number
  member: number
  operation?: number
  session?: number
  happened_at: string
  place: string
}
export type AccidentChange = Partial<AccidentTexts & { status: AccidentStatus; reported_on: string | null }>

export interface AccidentSource { department?: number; operation?: number; session?: number }
export interface AccidentOptions {
  departments: { id: number; name: string }[]
  department: number
  source: { title: string; place: string; at: string | null } | null
  people: { id: number; name: string }[]
}

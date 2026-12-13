import apiClient from './index'

export interface AwardCheck { label: string; ok: boolean | null }
export interface AwardProposal {
  member: { id: number; name: string; rank: string }
  rule: { id: number; kind: 'honour' | 'promotion'; name: string }
  status: 'due' | 'next_year'
  checks: AwardCheck[]
}
export interface AwardCondition { type: 'require' | 'exclude'; category: string; value: string }
export interface AwardRule {
  id: number
  kind: 'honour' | 'promotion'
  kind_display: string
  name: string
  person_kind: string
  level: string
  years_of_service: number | null
  service_from_age: number | null
  gender: '' | 'male' | 'female'
  previous_rank: string
  years_in_rank: number | null
  min_age: number | null
  required_course: string
  course_count: number | null
  other_course: string
  other_course_count: number | null
  position: string
  conditions: AwardCondition[]
  is_active: boolean
  from_mpf: boolean
}

export const awardsApi = {
  proposals: (year: number) =>
    apiClient.get<{ year: number; results: AwardProposal[]; incomplete_members: number }>('/awards/proposals/', { params: { year } }),
  grant: (member: number, rule: number, date: string) =>
    apiClient.post<{ event: number; rank: string }>('/awards/proposals/grant/', { member, rule, date }),
  rules: () => apiClient.get<AwardRule[]>('/awards/rules/'),
  createRule: (data: Partial<AwardRule>) => apiClient.post<AwardRule>('/awards/rules/', data),
  updateRule: (id: number, data: Partial<AwardRule>) => apiClient.patch<AwardRule>(`/awards/rules/${id}/`, data),
  removeRule: (id: number) => apiClient.delete(`/awards/rules/${id}/`),
}

/** Kurzbeschreibung einer Regel für die Übersicht. */
export function describeRule(rule: AwardRule): string {
  const parts: string[] = []
  if (rule.kind === 'honour') {
    if (rule.years_of_service) parts.push(`${rule.years_of_service} Dienstjahre`)
    if (rule.service_from_age) parts.push(`gezählt ab ${rule.service_from_age} Jahren`)
  } else {
    if (rule.previous_rank) parts.push(`aus ${rule.previous_rank}`)
    if (rule.years_in_rank) parts.push(`${rule.years_in_rank} Jahre im Dienstgrad`)
    if (rule.years_of_service) parts.push(`${rule.years_of_service} Dienstjahre`)
    if (rule.min_age) parts.push(`ab ${rule.min_age} Jahren`)
    if (rule.required_course || rule.course_count) parts.push(rule.required_course ? `Lehrgang ${rule.required_course}` : `${rule.course_count} Lehrgang/Lehrgänge`)
    if (rule.position) parts.push(`Dienststellung ${rule.position}`)
    if (rule.gender) parts.push(rule.gender === 'female' ? 'weiblich' : 'männlich')
  }
  for (const c of rule.conditions) parts.push(`${c.type === 'exclude' ? 'nicht' : 'nur'} ${c.category} ${c.value}`)
  return parts.join(' · ')
}

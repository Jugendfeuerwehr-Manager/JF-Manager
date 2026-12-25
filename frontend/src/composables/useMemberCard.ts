import { computed } from 'vue'
import { useDepartmentsStore } from '@/stores/departments'
import { useMemberCardFieldsStore } from '@/stores/memberCardFields'
import type { MemberColumn } from '@/types/memberTable'
import { defaultColumns } from '@/composables/useMembersTableState'

/**
 * What the phone cards show: the fields set for the department, then the columns this account chose.
 * The untouched standard columns add nothing, otherwise the department's choice would have no effect.
 */
export function cardColumns(available: MemberColumn[], fields: string[], chosen: MemberColumn[]): MemberColumn[] {
  const find = (key: string) => available.find((column) => column.key === key)
  // Without the birthday right the age takes its place.
  const base = fields.map((key) => find(key) ?? (key === 'birthday' ? find('age') : undefined))
  const isStandard = chosen.map((column) => column.key).join() === defaultColumns(available).join()
  const all = [...base, ...(isStandard ? [] : chosen)].filter((column): column is MemberColumn => column !== undefined)
  // The status has its fixed place on every card.
  return [...new Map(all.map((column) => [column.key, column])).values()].filter((column) => column.key !== 'status')
}

export function useMemberCard(available: () => MemberColumn[], chosen: () => MemberColumn[]) {
  const departments = useDepartmentsStore()
  const store = useMemberCardFieldsStore()
  const columns = computed(() => cardColumns(available(), store.fieldsFor(departments.activeDepartmentId), chosen()))
  return { cardColumns: columns, loadCardFields: store.fetchCardFields }
}

<template>
  <!-- Desktop table -->
  <MembersTable
    v-if="!isMobile"
    :members="members"
    :loading="loading"
    :first="first"
    :rows="rows"
    :total-records="totalRecords"
    :departments="departments"
    :columns="columns"
    :sort-field="sortField"
    :sort-order="sortOrder"
    :selectable="selectable"
    :selection="selection"
    @update:selection="emit('update:selection', $event)"
    @page="emit('page', $event)"
    @sort="emit('sort', $event)"
    @view="emit('view', $event)"
    @edit="emit('edit', $event)"
    @delete="emit('delete', $event)"
    @reorder="emit('reorder', $event)"
  >
    <template #empty><slot name="empty" /></template>
  </MembersTable>

  <!-- Mobile cards -->
  <MembersMobileList
    v-else
    :members="members"
    :loading="loading"
    :rows="rows"
    :total-records="totalRecords"
    :first="first"
    :columns="cardColumns"
    :departments="departments"
    @page="emit('page', $event)"
    @view="emit('view', $event)"
    @edit="emit('edit', $event)"
    @delete="emit('delete', $event)"
  >
    <template #empty><slot name="empty" /></template>
  </MembersMobileList>
</template>

<script setup lang="ts">
import { useMobile } from '@/composables/useMobile'
import MembersTable from '@/components/members/organisms/MembersTable.vue'
import MembersMobileList from '@/components/members/organisms/MembersMobileList.vue'
import type { Member } from '@/types/members'
import type { MemberColumn } from '@/types/memberTable'
import type { Department } from '@/types/departments'
import type { DataTableSortEvent, DataTablePageEvent } from 'primevue/datatable'

interface Props {
  members: Member[]
  loading: boolean
  first: number
  rows: number
  totalRecords: number
  departments?: Department[]
  columns: MemberColumn[]
  /** On the phone cards, below the name. */
  cardColumns: MemberColumn[]
  sortField?: string
  sortOrder?: 1 | -1
  selectable?: boolean
  selection?: Member[]
}

withDefaults(defineProps<Props>(), {
  departments: () => [],
  sortField: undefined,
  sortOrder: 1,
  selectable: false,
  selection: () => [],
})

const emit = defineEmits<{
  page: [event: DataTablePageEvent | { first: number; rows: number }]
  sort: [event: DataTableSortEvent]
  view: [member: Member]
  edit: [member: Member]
  delete: [member: Member]
  'update:selection': [members: Member[]]
  reorder: [keys: string[]]
}>()

const { isMobile } = useMobile()
</script>

<template>
  <Card class="table-card">
    <template #content>
      <div @dragstart.capture="onDragStart" @dragover.capture="onDragOver" @drop.capture="onDrop" @dragend="endDrag">
      <DataTable
        :value="members"
        :lazy="true"
        :paginator="true"
        :rows="rows"
        :first="first"
        :total-records="totalRecords"
        :loading="loading"
        :rows-per-page-options="[10, 20, 50]"
        paginator-template="FirstPageLink PrevPageLink PageLinks NextPageLink LastPageLink CurrentPageReport RowsPerPageDropdown"
        current-page-report-template="{first} bis {last} von {totalRecords}"
        removable-sort
        scrollable
        :sort-field="sortField"
        :sort-order="sortOrder"
        @page="emit('page', $event)"
        @sort="emit('sort', $event)"
        @row-click="(e) => emit('view', e.data)"
        class="clickable-rows"
        data-key="id"
        :selection="selection"
        :select-all="allOnPageSelected"
        @update:selection="emit('update:selection', $event)"
        @select-all-change="togglePage($event.checked)"
      >
        <Column v-if="selectable" selection-mode="multiple" frozen :style="{ width: '3rem' }" />
        <Column field="lastname" header="Name" sortable frozen class="name-column">
          <template #body="{ data }">
            <MemberIdentity :member="data">
              <span v-if="data.age && !showsAge">{{ data.age }} Jahre</span>
              <!-- Keeps MemberIdentity from falling back to its own line with age and groups. -->
              <span v-else-if="!data.has_alert"></span>
              <span v-if="data.has_alert" class="alert-hint" v-tooltip.top="'In den letzten Diensten häufig nicht anwesend'"><i class="pi pi-exclamation-triangle" aria-hidden="true"></i>Teilnahme prüfen</span>
            </MemberIdentity>
          </template>
        </Column>
        <Column
          v-for="column in columns"
          :key="column.key"
          :column-key="column.key"
          :field="column.sortField"
          :sort-field="column.sortField"
          :sortable="!!column.sortField"
          :class="{ 'wide-column': column.key === 'qualifications', 'email-column': column.key === 'email' }"
          :pt="{ headerCell: { draggable: true, 'data-column': column.key } }"
        >
          <template #header>
            <span class="column-title" title="Ziehen, um die Spalte zu verschieben">{{ column.label }}</span>
          </template>
          <template #body="{ data }"><MemberCell :member="data" :column="column" :departments="departments" /></template>
        </Column>

        <Column :style="{ width: '7rem' }" frozen align-frozen="right">
          <template #header><span class="sr-only">Aktionen</span></template>
          <template #body="{ data }">
            <div class="action-buttons">
              <Button icon="pi pi-pencil" text rounded severity="secondary" :aria-label="`${data.full_name} bearbeiten`" v-tooltip.top="'Bearbeiten'" @click.stop="emit('edit', data)" />
              <Button icon="pi pi-trash" text rounded severity="danger" :aria-label="`${data.full_name} löschen`" v-tooltip.top="'Löschen'" @click.stop="emit('delete', data)" />
            </div>
          </template>
        </Column>
        <template #empty><slot name="empty">Keine Mitglieder gefunden.</slot></template>
      </DataTable>
      </div>
    </template>
  </Card>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import Card from 'primevue/card'
import DataTable from 'primevue/datatable'
import Column from 'primevue/column'
import Button from 'primevue/button'
import MemberIdentity from '@/components/members/atoms/MemberIdentity.vue'
import MemberCell from '@/components/members/molecules/MemberCell.vue'
import { moveKey } from '@/utils/memberColumns'
import type { MemberColumn } from '@/types/memberTable'
import type { Member } from '@/types/members'
import type { Department } from '@/types/departments'
import type { DataTableSortEvent, DataTablePageEvent } from 'primevue/datatable'

interface Props {
  members: Member[]
  loading: boolean
  first: number
  rows: number
  totalRecords: number
  /** Shown columns in order, without the fixed name column. */
  columns: MemberColumn[]
  sortField?: string
  sortOrder?: 1 | -1
  departments?: Department[]
  /** Shows checkboxes; the selection survives paging and filtering. */
  selectable?: boolean
  selection?: Member[]
}

const props = withDefaults(defineProps<Props>(), {
  departments: () => [],
  sortField: undefined,
  sortOrder: 1,
  selectable: false,
  selection: () => [],
})

const emit = defineEmits<{
  page: [event: DataTablePageEvent]
  sort: [event: DataTableSortEvent]
  view: [member: Member]
  edit: [member: Member]
  delete: [member: Member]
  'update:selection': [members: Member[]]
  /** Column keys in their new order. */
  reorder: [keys: string[]]
}>()

const showsAge = computed(() => props.columns.some((column) => column.key === 'age'))

// ── Drag column headers ──────────────────────────────────────────────────
// Mouse only; the column drawer offers the same for touch and keyboard. DataTable's own
// `reorderableColumns` keeps a private order that would ignore later changes from the drawer.
//
// The marks are set on the cells directly: DataTable rebuilds the header content on every
// render, and a drop target that disappears under the pointer cancels the drop.
let dragged: HTMLElement | null = null
let marked: HTMLElement | null = null

const position = (cell: HTMLElement | null) => props.columns.findIndex((column) => column.key === cell?.dataset.column)
const headerCell = (event: DragEvent) => (event.target as HTMLElement).closest?.<HTMLElement>('th[data-column]') ?? null

function mark(cell: HTMLElement | null) {
  if (cell === marked) return
  marked?.classList.remove('drop-before', 'drop-after')
  marked = cell
  cell?.classList.add(position(dragged) < position(cell) ? 'drop-after' : 'drop-before')
}

// These run in the capture phase and stop the event: DataTable reorders on every drop by itself.
function onDragStart(event: DragEvent) {
  const cell = headerCell(event)
  if (!cell) return
  event.stopPropagation()
  dragged = cell
  cell.classList.add('drag-source')
  if (!event.dataTransfer) return
  event.dataTransfer.effectAllowed = 'move'
  event.dataTransfer.setData('text/plain', cell.dataset.column ?? '')
}

function onDragOver(event: DragEvent) {
  if (!dragged) return
  event.stopPropagation()
  const cell = headerCell(event)
  mark(cell === dragged ? null : cell)
  if (marked) event.preventDefault()
}

function onDrop(event: DragEvent) {
  if (!dragged) return
  event.stopPropagation()
  event.preventDefault()
  const keys = props.columns.map((column) => column.key)
  const next = moveKey(keys, position(dragged), position(headerCell(event)))
  endDrag()
  if (next !== keys) emit('reorder', next)
}

function endDrag() {
  mark(null)
  dragged?.classList.remove('drag-source')
  dragged = null
}

const selectedIds = computed(() => new Set(props.selection.map((member) => member.id)))
const allOnPageSelected = computed(
  () => props.members.length > 0 && props.members.every((member) => selectedIds.value.has(member.id)),
)

/** The header checkbox changes this page only; members ticked on other pages stay ticked. */
function togglePage(checked: boolean) {
  const pageIds = new Set(props.members.map((member) => member.id))
  const others = props.selection.filter((member) => !pageIds.has(member.id))
  emit('update:selection', checked ? [...others, ...props.members] : others)
}
</script>

<style scoped>
.table-card {
  overflow: hidden;
}

.table-card :deep(.p-card-body) {
  padding: 0;
}

.table-card :deep(.p-datatable-tbody > tr > td) {
  padding-block: var(--jf-space-1-5);
}

.action-buttons {
  display: flex;
  gap: var(--jf-space-0-5);
  justify-content: flex-end;
}

.table-card :deep(th[draggable='true']) {
  cursor: grab;
}

.table-card :deep(th.drag-source) {
  opacity: 0.5;
}

.table-card :deep(th.drop-before) {
  box-shadow: inset 3px 0 0 var(--jf-color-primary);
}

.table-card :deep(th.drop-after) {
  box-shadow: inset -3px 0 0 var(--jf-color-primary);
}

.table-card :deep(.name-column) {
  min-width: 14rem;
}

.table-card :deep(.wide-column) {
  min-width: 20rem;
}

.table-card :deep(.email-column) {
  min-width: 16rem;
}

.table-card :deep(a[href^='tel:']) {
  white-space: nowrap;
}

/* Marks where scrolled columns disappear below the fixed ones. */
.table-card :deep(.p-datatable-frozen-column:last-child) {
  border-left: 1px solid var(--jf-color-border);
}

.column-title {
  display: inline-block;
  max-width: 12rem;
  font-weight: var(--jf-weight-semibold);
}

.alert-hint {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  color: var(--p-amber-800);
  font-weight: var(--jf-weight-semibold);
}

.app-dark .alert-hint {
  color: var(--p-amber-300);
}

.alert-hint i {
  font-size: 0.75rem;
}

.sr-only {
  position: absolute;
  width: 1px;
  height: 1px;
  overflow: hidden;
  clip: rect(0 0 0 0);
  white-space: nowrap;
}

.clickable-rows :deep(tbody tr) {
  cursor: pointer;
  transition: background-color var(--jf-duration);
}

.clickable-rows :deep(tbody tr:hover) {
  background-color: var(--surface-hover) !important;
}
</style>

<template>
  <div ref="root" class="field-grid" role="group" aria-label="Angaben je Mitglied">
    <table>
      <thead>
        <tr>
          <th scope="col">Mitglied</th>
          <th v-for="field in fields" :key="field.key" scope="col">{{ customFieldLabel(field.key) }}</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="(member, row) in recipients" :key="member.id">
          <th scope="row">{{ member.lastname }}, {{ member.name }}</th>
          <td v-for="(field, column) in fields" :key="field.key">
            <span class="field-grid__label" aria-hidden="true">{{ customFieldLabel(field.key) }}</span>
            <InputText
              :model-value="entries[field.key]?.individual[member.id] ?? ''"
              :data-cell="`${row}-${column}`"
              :aria-label="`${customFieldLabel(field.key)} für ${member.name} ${member.lastname}`"
              :maxlength="MAX_ENTRY_LENGTH"
              autocomplete="off"
              fluid
              @update:model-value="(value) => emit('change', [{ key: field.key, member: member.id, value: value ?? '' }])"
              @keydown.enter.prevent="focusCell(row + ($event.shiftKey ? -1 : 1), column)"
              @keydown.down.prevent="focusCell(row + 1, column)"
              @keydown.up.prevent="focusCell(row - 1, column)"
              @paste="onPaste($event, row, column)"
            />
          </td>
        </tr>
      </tbody>
    </table>
  </div>
</template>

<script setup lang="ts">
/** One input per member and field. Cells copied from a spreadsheet fill the grid from the focused cell on. */
import { ref } from 'vue'
import InputText from 'primevue/inputtext'
import type { CustomFieldEntry, DocumentCustomField, DocumentRecipient } from '@/types/documents'
import { customFieldLabel, MAX_ENTRY_LENGTH, parseSpreadsheetCells } from '@/utils/customFields'

export interface CellChange {
  key: string
  member: number
  value: string
}

const props = defineProps<{
  fields: DocumentCustomField[]
  recipients: DocumentRecipient[]
  entries: Record<string, CustomFieldEntry>
}>()
const emit = defineEmits<{
  change: [changes: CellChange[]]
  /** After pasting several cells: how many were filled, and what lay outside the table. */
  pasted: [result: { rows: number; extraRows: number; extraColumns: number }]
}>()

const root = ref<HTMLElement | null>(null)

function focusCell(row: number, column: number) {
  const input = root.value?.querySelector<HTMLInputElement>(`[data-cell="${row}-${column}"]`)
  input?.focus()
  input?.select()
}

function onPaste(event: ClipboardEvent, row: number, column: number) {
  const cells = parseSpreadsheetCells(event.clipboardData?.getData('text/plain') ?? '')
  const width = Math.max(...cells.map((line) => line.length))
  // A single value goes into the input as usual, at the cursor.
  if (cells.length === 1 && width === 1) return
  event.preventDefault()
  const members = props.recipients.slice(row, row + cells.length)
  const fields = props.fields.slice(column, column + width)
  emit(
    'change',
    members.flatMap((member, line) =>
      fields.flatMap((field, offset) => {
        const value = cells[line]![offset]
        return value === undefined ? [] : [{ key: field.key, member: member.id, value }]
      }),
    ),
  )
  emit('pasted', {
    rows: members.length,
    extraRows: cells.length - members.length,
    extraColumns: width - fields.length,
  })
}
</script>

<style scoped>
.field-grid {
  max-height: min(50vh, 32rem);
  overflow: auto;
  border: 1px solid var(--jf-color-border);
  border-radius: var(--jf-radius-md);
}

.field-grid table {
  width: 100%;
  border-collapse: separate;
  border-spacing: 0;
}

.field-grid th,
.field-grid td {
  padding: var(--jf-space-0-5) var(--jf-space-1);
  border-bottom: 1px solid var(--jf-color-border);
  text-align: left;
}

.field-grid tbody tr:last-child > * { border-bottom: 0; }
.field-grid td { min-width: 11rem; }

.field-grid thead th {
  position: sticky;
  top: 0;
  z-index: 2;
  background: var(--jf-color-card);
  font-size: var(--jf-text-sm);
}

.field-grid tbody th {
  position: sticky;
  left: 0;
  z-index: 1;
  background: var(--jf-color-card);
  font-weight: var(--jf-weight-medium);
}

.field-grid thead th:first-child {
  left: 0;
  z-index: 3;
}

.field-grid__label { display: none; }

/* One block per member: no sideways scrolling, and the page itself scrolls. */
@media (max-width: 767px) {
  .field-grid { max-height: none; overflow: visible; }
  .field-grid thead { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); }
  .field-grid table, .field-grid tbody, .field-grid tr, .field-grid th, .field-grid td { display: block; }
  .field-grid tr { padding: var(--jf-space-1); border-bottom: 1px solid var(--jf-color-border); }
  .field-grid tr:last-child { border-bottom: 0; }
  .field-grid tbody :is(th, td) { position: static; padding: var(--jf-space-0-5) 0; border: 0; }
  .field-grid tbody th { font-weight: var(--jf-weight-semibold); }
  .field-grid__label { display: block; font-size: var(--jf-text-sm); color: var(--jf-color-text-muted); }
  .field-grid :deep(input) { min-height: 44px; }
}
</style>

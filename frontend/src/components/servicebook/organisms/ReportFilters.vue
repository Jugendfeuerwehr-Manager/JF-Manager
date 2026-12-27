<template>
  <form class="filters" aria-label="Filter der Auswertung" @submit.prevent>
    <label>Zeitraum
      <select :value="modelValue.range" @change="update({ range: ($event.target as HTMLSelectElement).value as ReportRange })">
        <option v-for="option in REPORT_RANGES" :key="option.value" :value="option.value">{{ option.label }}</option>
      </select>
    </label>
    <template v-if="modelValue.range === 'custom'">
      <label>Von<input type="date" :value="modelValue.from" @change="update({ from: ($event.target as HTMLInputElement).value })"></label>
      <label>Bis<input type="date" :value="modelValue.to" @change="update({ to: ($event.target as HTMLInputElement).value })"></label>
    </template>
    <label>Personen
      <select :value="modelValue.people" @change="update({ people: ($event.target as HTMLSelectElement).value as ReportPeople })">
        <option value="both">{{ labels.members }} und {{ labels.staff }}</option>
        <option value="members">Nur {{ labels.members }}</option>
        <option value="staff">Nur {{ labels.staff }}</option>
      </select>
    </label>
    <label v-if="modelValue.people !== 'staff' && (groups.length || modelValue.group)">Gruppe
      <select :value="modelValue.group ?? ''" @change="update({ group: Number(($event.target as HTMLSelectElement).value) || null })">
        <option value="">Alle Gruppen</option>
        <option v-for="group in groups" :key="group.id" :value="group.id">{{ group.name }}</option>
        <option v-if="modelValue.group && !groups.some((group) => group.id === modelValue.group)" :value="modelValue.group">Gewählte Gruppe (ohne Einträge)</option>
      </select>
    </label>
    <label class="filters__check">
      <input type="checkbox" :checked="modelValue.compare" @change="update({ compare: ($event.target as HTMLInputElement).checked })">
      Mit Vorjahr vergleichen
    </label>
  </form>
</template>

<script setup lang="ts">
import type { ReportGroupKey, ReportPeople } from '@/utils/attendanceReport'
import { REPORT_RANGES, type ReportRange } from '@/utils/reportPeriod'

export interface ReportFilterState {
  range: ReportRange
  /** Only used for a custom period. */
  from: string
  to: string
  people: ReportPeople
  group: number | null
  compare: boolean
}

const props = defineProps<{
  modelValue: ReportFilterState
  groups: { id: number; name: string }[]
  labels: Record<ReportGroupKey, string>
}>()
const emit = defineEmits<{ 'update:modelValue': [value: ReportFilterState] }>()

function update(change: Partial<ReportFilterState>) {
  emit('update:modelValue', { ...props.modelValue, ...change })
}
</script>

<style scoped>
.filters { display: flex; flex-wrap: wrap; align-items: flex-end; gap: var(--jf-space-1-5); padding: var(--jf-space-2); border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-lg); background: var(--jf-color-card); }
label { display: flex; flex: 1 1 10rem; flex-direction: column; gap: var(--jf-space-0-5); min-width: 0; font-size: var(--jf-text-sm); color: var(--jf-color-text-muted); }
select, input[type='date'] { width: 100%; min-height: var(--jf-touch-target); box-sizing: border-box; padding: 0 var(--jf-space-1); border: 1px solid var(--p-form-field-border-color); border-radius: var(--jf-radius-md); background: var(--p-form-field-background); color: var(--jf-color-text); font: inherit; font-size: 1rem; }
select:focus-visible, input:focus-visible { outline: var(--jf-focus-ring); outline-offset: 1px; }
.filters__check { flex: 0 1 auto; flex-direction: row; align-items: center; gap: var(--jf-space-1); min-height: var(--jf-touch-target); color: var(--jf-color-text); font-size: var(--jf-text-md); cursor: pointer; }
.filters__check input { width: 1.25rem; height: 1.25rem; margin: 0; accent-color: var(--jf-color-primary); }
@media (max-width: 640px) { label:not(.filters__check) { flex-basis: calc(50% - var(--jf-space-1-5)); } }
</style>

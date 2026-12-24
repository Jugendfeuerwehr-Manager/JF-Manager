<template>
  <section aria-labelledby="step-times">
    <h2 id="step-times">Zeiten und Kilometer</h2>
    <p class="lead">„Jetzt“ übernimmt die aktuelle Uhrzeit. Liegt eine Zeit nach Mitternacht, setzt der JF Manager den nächsten Tag.</p>
    <div class="times">
      <div v-for="row in rows" :key="row.field" class="tile time">
        <label :for="`t-${row.field}`">{{ row.label }}</label>
        <input :id="`t-${row.field}`" type="time" :value="toClock(times[row.field])" :disabled="disabled" @change="type(row.field, ($event.target as HTMLInputElement).value)" />
        <span class="muted">{{ dayOf(row.field) }}</span>
        <button type="button" class="tile now" :disabled="disabled" :aria-label="`${row.label}: jetzt`" @click="set(row.field, new Date().toISOString())">Jetzt</button>
      </div>
    </div>
    <div class="tile km">
      <StepperField label="Gefahrene Kilometer" unit="km" :model-value="kilometres" :max="99999" decimal large :disabled="disabled" @update:model-value="setKilometres" />
    </div>
    <p class="lead">Fahrt und Kilometer stehen nach dem Absenden auch im Fahrtenbuch.</p>
  </section>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import StepperField from '@/components/operations/atoms/StepperField.vue'
import type { OperationVehicleTimes } from '@/types/operations'
import { clockAfter, toClock } from '@/utils/operationTime'

type Field = Exclude<keyof OperationVehicleTimes, 'kilometres'>
const props = defineProps<{ times: OperationVehicleTimes; alarmAt: string; disabled?: boolean }>()
const emit = defineEmits<{ change: [times: OperationVehicleTimes] }>()

const rows: { field: Field; label: string }[] = [
  { field: 'departed_at', label: 'Ausgerückt' },
  { field: 'arrived_at', label: 'An Einsatzstelle' },
  { field: 'left_at', label: 'Von Einsatzstelle' },
  { field: 'returned_at', label: 'Eingerückt' },
]
const kilometres = computed(() => (props.times.kilometres === null ? null : Number(props.times.kilometres)))

function set(field: Field, value: string | null) {
  emit('change', { ...props.times, [field]: value })
}
function type(field: Field, clock: string) {
  const earlier = rows.slice(0, rows.findIndex((row) => row.field === field)).map((row) => props.times[row.field])
  set(field, clockAfter(earlier.filter(Boolean).pop() ?? props.alarmAt, clock))
}
function setKilometres(value: number | null) {
  emit('change', { ...props.times, kilometres: value === null ? null : String(value) })
}
/** The date only when it is not the day of the alarm. */
function dayOf(field: Field) {
  const value = props.times[field]
  if (!value || new Date(value).toDateString() === new Date(props.alarmAt).toDateString()) return ''
  return new Date(value).toLocaleDateString('de-DE', { weekday: 'short', day: '2-digit', month: '2-digit' })
}
</script>

<style scoped src="./vehicleReport.css"></style>
<style scoped>
.times { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(11rem, 100%), 1fr)); gap: var(--jf-space-1-5); }
.time { display: grid; gap: var(--jf-space-0-5); align-content: start; padding: var(--jf-space-1-5) var(--jf-space-2); }
.time label { color: var(--jf-color-text-muted); font-size: var(--jf-text-md); }
.time input { width: 100%; min-height: 3.5rem; border: 0; background: transparent; color: var(--jf-color-text); font: inherit; font-size: var(--jf-text-2xl); font-weight: var(--jf-weight-bold); }
.time input:focus-visible { outline: var(--jf-focus-ring); outline-offset: 2px; }
.now { min-height: 3rem; font-size: var(--jf-text-md); font-weight: var(--jf-weight-semibold); }
.km { padding: var(--jf-space-2); max-width: 26rem; }
</style>

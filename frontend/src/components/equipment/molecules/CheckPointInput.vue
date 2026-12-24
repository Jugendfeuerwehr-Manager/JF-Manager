<template>
  <div v-if="point.kind === 'boolean'" class="yesno" role="group" :aria-label="label">
    <button type="button" class="yes" :aria-pressed="modelValue === true" :disabled="disabled" @click="emit('update:modelValue', true)">Ja</button>
    <button type="button" class="no" :aria-pressed="modelValue === false" :disabled="disabled" @click="emit('update:modelValue', false)">Nein</button>
  </div>
  <input
    v-else type="text" class="value" :class="{ good: ok === true, bad: ok === false }" :value="modelValue ?? ''" :inputmode="point.kind === 'numeric' ? 'decimal' : 'text'" autocomplete="off"
    :aria-label="label" :aria-invalid="ok === false || undefined" :disabled="disabled" @input="emit('update:modelValue', ($event.target as HTMLInputElement).value)"
  />
</template>

<script setup lang="ts">
import { computed } from 'vue'
import type { ChecklistPoint } from '@/types/equipment'
import { checkPoint } from '@/utils/inspectionChecks'

const props = defineProps<{ point: ChecklistPoint; modelValue?: string | boolean; label: string; disabled?: boolean }>()
const emit = defineEmits<{ 'update:modelValue': [value: string | boolean] }>()
const ok = computed(() => checkPoint(props.point, props.modelValue))
</script>

<style scoped>
.yesno { display: inline-flex; border: 1px solid var(--jf-color-text-muted); border-radius: var(--jf-radius-md); overflow: hidden; }
.yesno button { min-width: 3.25rem; min-height: var(--jf-touch-target); border: 0; background: var(--jf-color-card); color: var(--jf-color-text); font: inherit; font-size: var(--jf-text-sm); cursor: pointer; }
.yesno button + button { border-left: 1px solid var(--jf-color-text-muted); }
.yesno button[aria-pressed='true'] { font-weight: var(--jf-weight-bold); }
.yes[aria-pressed='true'] { background: var(--jf-color-success-surface); color: var(--jf-color-success); }
.no[aria-pressed='true'] { background: var(--jf-color-danger-surface); color: var(--jf-color-danger); }
.yesno button:focus-visible { outline: var(--jf-focus-ring); outline-offset: -2px; }
.value { width: 6.5rem; min-height: var(--jf-touch-target); padding: 0 var(--jf-space-1-5); border: 1px solid var(--jf-color-text-muted); border-radius: var(--jf-radius-md); background: var(--jf-color-card); color: var(--jf-color-text); font: inherit; font-size: 1rem; text-align: right; }
.value:focus-visible { outline: var(--jf-focus-ring); outline-offset: 1px; }
.good { border-color: var(--jf-color-success); }
.bad { border: 2px solid var(--jf-color-danger); }
</style>

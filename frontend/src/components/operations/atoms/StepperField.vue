<template>
  <div class="stepper" :class="{ 'stepper--large': large }">
    <label :for="id">{{ label }}<span v-if="unit" class="stepper__unit"> in {{ unit }}</span></label>
    <div class="stepper__row">
      <button type="button" :aria-label="`${label} verringern`" :disabled="disabled || modelValue === null || modelValue <= 0" @click="shift(-1)">−</button>
      <input :id="id" type="number" inputmode="decimal" min="0" :max="max" step="any" :value="modelValue ?? ''" placeholder="–" :disabled="disabled" @change="type" />
      <button type="button" :aria-label="`${label} erhöhen`" :disabled="disabled || (modelValue ?? 0) >= max" @click="shift(1)">+</button>
    </div>
  </div>
</template>

<script setup lang="ts">
import { useId } from 'vue'

/** A number with large minus and plus buttons; empty means "not recorded", which is different from zero. */
interface Props { modelValue: number | null; label: string; unit?: string; step?: number; start?: number; max?: number; large?: boolean; decimal?: boolean; disabled?: boolean }
const props = withDefaults(defineProps<Props>(), { unit: '', step: 1, start: 0, max: 32767 })
const emit = defineEmits<{ 'update:modelValue': [value: number | null] }>()
const id = useId()

const limit = (value: number) => Math.min(props.max, Math.max(0, props.decimal ? Math.round(value * 10) / 10 : Math.round(value)))

function shift(direction: 1 | -1) {
  // The first tap on "+" starts at the usual value, e.g. 300 bar
  const next = props.modelValue === null ? props.start || props.step : props.modelValue + direction * props.step
  emit('update:modelValue', limit(next))
}

function type(event: Event) {
  const field = event.target as HTMLInputElement
  const value = field.value.trim() === '' ? null : Number(field.value)
  const next = value === null || Number.isNaN(value) ? null : limit(value)
  field.value = next === null ? '' : String(next)
  emit('update:modelValue', next)
}
</script>

<style scoped>
.stepper { display: grid; gap: var(--jf-space-0-5); min-width: 0; color: var(--jf-color-text); font-size: var(--jf-text-sm); }
.stepper label { font-weight: var(--jf-weight-semibold); }
.stepper__unit { color: var(--jf-color-text-muted); font-weight: 400; }
.stepper__row { display: flex; gap: var(--jf-space-0-5); }
.stepper button, .stepper input { min-height: var(--jf-touch-target); border: 1px solid var(--jf-color-text-muted); border-radius: var(--jf-radius-md); background: var(--jf-color-card); color: var(--jf-color-text); font: inherit; }
.stepper button { flex: none; width: var(--jf-touch-target); font-size: var(--jf-text-xl); cursor: pointer; }
.stepper button:disabled { cursor: default; opacity: 0.45; }
.stepper input { flex: 1 1 4rem; width: 4rem; min-width: 0; max-width: 8rem; padding: 0 var(--jf-space-0-5); text-align: center; font-weight: var(--jf-weight-semibold); appearance: textfield; }
.stepper input::-webkit-inner-spin-button { display: none; }
.stepper button:focus-visible, .stepper input:focus-visible { outline: var(--jf-focus-ring); outline-offset: 2px; }
.stepper--large { font-size: var(--jf-text-md); }
.stepper--large button, .stepper--large input { min-height: 4rem; border-width: 2px; border-radius: var(--jf-radius-lg); }
.stepper--large button { width: 4rem; font-size: var(--jf-text-2xl); }
.stepper--large input { font-size: var(--jf-text-xl); }
</style>

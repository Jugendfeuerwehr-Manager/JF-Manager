<template>
  <div class="chips" :class="{ 'chips--large': large }" role="group" :aria-label="label">
    <button
      v-for="option in options" :key="option" type="button" class="chip" :class="{ 'is-on': isOn(option) }"
      :aria-pressed="isOn(option)" :disabled="disabled" @click="pick(option)"
    ><i v-if="isOn(option)" class="pi pi-check" aria-hidden="true"></i>{{ option }}</button>
  </div>
</template>

<script setup lang="ts">
/** Answers as buttons. One tap selects, a second tap on the same answer clears it. */
interface Props { modelValue: string | string[] | null; options: string[]; label: string; multiple?: boolean; large?: boolean; disabled?: boolean }
const props = defineProps<Props>()
const emit = defineEmits<{ 'update:modelValue': [value: string | string[] | null] }>()

const isOn = (option: string) => (Array.isArray(props.modelValue) ? props.modelValue.includes(option) : props.modelValue === option)

function pick(option: string) {
  if (!props.multiple) return emit('update:modelValue', isOn(option) ? null : option)
  const chosen = Array.isArray(props.modelValue) ? props.modelValue : []
  emit('update:modelValue', isOn(option) ? chosen.filter((value) => value !== option) : [...chosen, option])
}
</script>

<style scoped>
.chips { display: flex; flex-wrap: wrap; gap: var(--jf-space-1); }
.chip { display: inline-flex; align-items: center; gap: var(--jf-space-0-5); min-height: var(--jf-touch-target); padding: 0 var(--jf-space-2); border: 1px solid var(--jf-color-text-muted); border-radius: var(--jf-radius-md); background: var(--jf-color-card); color: var(--jf-color-text); font: inherit; font-size: var(--jf-text-sm); text-align: left; cursor: pointer; }
.chip.is-on { border-color: var(--jf-color-primary); background: var(--jf-color-selected); color: var(--jf-color-selected-text); font-weight: var(--jf-weight-semibold); }
.chip:focus-visible { outline: var(--jf-focus-ring); outline-offset: 2px; }
.chip:disabled { cursor: default; opacity: 0.7; }
.chips--large .chip { min-height: 4rem; padding: 0 1.375rem; border-width: 2px; border-radius: var(--jf-radius-lg); font-size: var(--jf-text-lg); font-weight: var(--jf-weight-semibold); }
@media (max-width: 599px) { .chips--large .chip { min-height: 3.25rem; font-size: var(--jf-text-md); } }
</style>

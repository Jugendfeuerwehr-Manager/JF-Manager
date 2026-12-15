<template>
  <div class="size-stepper" :class="{ 'size-stepper--active': active, 'size-stepper--counted': value !== null, 'size-stepper--stacked': stacked }">
    <button type="button" class="size-stepper__minus" :aria-label="`${label}: eins weniger`" :disabled="disabled || !value" @click="emit('dec')">
      <i class="pi pi-minus" aria-hidden="true"></i>
    </button>
    <button type="button" class="size-stepper__plus" :aria-label="`${label}: eins mehr, jetzt ${value ?? 'nicht gezählt'}`" :disabled="disabled" @click="emit('inc')">
      <span class="size-stepper__text">
        <span class="size-stepper__label">{{ label }}</span>
        <span v-if="stacked" class="size-stepper__value">{{ value ?? '–' }}</span>
        <span v-if="hint" class="size-stepper__hint">{{ hint }}</span>
      </span>
      <span v-if="!stacked" class="size-stepper__value">{{ value ?? '–' }}</span>
      <span class="size-stepper__icon" aria-hidden="true"><i class="pi pi-plus"></i></span>
    </button>
  </div>
</template>

<script setup lang="ts">
interface Props {
  label: string
  value: number | null
  hint?: string
  active?: boolean
  disabled?: boolean
  /** Narrow tiles: size label above the number. */
  stacked?: boolean
}
withDefaults(defineProps<Props>(), { hint: '', active: false, disabled: false, stacked: false })
const emit = defineEmits<{ inc: []; dec: [] }>()
</script>

<style scoped>
.size-stepper {
  display: flex;
  min-height: 3.5rem;
  border: 1px solid var(--jf-color-border);
  border-radius: var(--jf-radius-lg);
  background: var(--jf-color-card);
  overflow: hidden;
}
.size-stepper--counted { border-color: var(--p-green-200); background: var(--jf-color-success-surface); }
.size-stepper--active { border: 2px solid var(--jf-color-primary); background: var(--p-primary-50); }
.size-stepper button {
  font: inherit;
  border: 0;
  background: transparent;
  color: var(--jf-color-text);
  cursor: pointer;
  touch-action: manipulation;
}
.size-stepper button:disabled { cursor: default; opacity: 0.45; }
.size-stepper button:focus-visible { outline: var(--jf-focus-ring); outline-offset: -3px; }
.size-stepper__minus {
  width: 3rem;
  flex-shrink: 0;
  border-right: 1px solid var(--jf-color-border) !important;
}
.size-stepper__plus {
  flex: 1;
  min-width: 0;
  display: flex;
  align-items: center;
  gap: var(--jf-space-1);
  padding: 0 var(--jf-space-1) 0 var(--jf-space-1-5) !important;
  text-align: left;
}
.size-stepper__text { flex: 1; min-width: 0; display: flex; flex-direction: column; }
.size-stepper__label { font-weight: var(--jf-weight-bold); }
.size-stepper__hint {
  font-size: var(--jf-text-xs);
  color: var(--jf-color-text-muted);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.size-stepper__value {
  min-width: 2.25rem;
  text-align: right;
  font-size: var(--jf-text-2xl);
  font-weight: 800;
  font-variant-numeric: tabular-nums;
}
.size-stepper--stacked .size-stepper__label { font-size: var(--jf-text-sm); font-weight: var(--jf-weight-semibold); color: var(--jf-color-text-muted); }
.size-stepper--stacked .size-stepper__value { text-align: left; line-height: 1.1; }
.size-stepper--stacked { min-height: 4rem; }
.size-stepper:not(.size-stepper--counted) .size-stepper__value { color: var(--jf-color-text-muted); }
.size-stepper__icon {
  width: 1.9rem;
  height: 1.9rem;
  flex-shrink: 0;
  border-radius: 999px;
  display: flex;
  align-items: center;
  justify-content: center;
  background: var(--p-surface-100);
  font-size: 0.8rem;
}
.size-stepper--active .size-stepper__icon { background: var(--jf-color-primary); color: var(--jf-color-on-primary); }
</style>

<template>
  <div class="settings-row" :class="{ 'settings-row--stack': stack, 'settings-row--compact': compact }">
    <div class="settings-row__text">
      <label :for="fieldId">
        {{ label }}
        <span v-if="required" class="settings-row__required" aria-hidden="true">*</span>
      </label>
      <small v-if="helpText || $slots.help" :id="`${fieldId}-help`"><slot name="help">{{ helpText }}</slot></small>
    </div>
    <div class="settings-row__control">
      <slot />
      <small v-if="errorMessage" class="settings-row__error" role="alert">{{ errorMessage }}</small>
    </div>
  </div>
</template>

<script setup lang="ts">
/** One setting: name and explanation on the left, the control on the right; below each other when narrow. */
interface Props {
  label: string
  fieldId: string
  helpText?: string
  errorMessage?: string
  required?: boolean
  /** For long texts and wide controls. */
  stack?: boolean
  /** For switches and short values: stays in one line on phones, too. */
  compact?: boolean
}

defineProps<Props>()
</script>

<style scoped>
.settings-row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--jf-space-1) var(--jf-space-3);
  min-width: 0;
  padding: var(--jf-space-1-5) 0;
}
.settings-row + .settings-row { border-top: 1px solid var(--jf-color-border); }
.settings-row__text { flex: 2 1 14rem; min-width: 0; display: flex; flex-direction: column; gap: 2px; }
.settings-row__text label { font-weight: var(--jf-weight-semibold); color: var(--jf-color-text); }
.settings-row__text small { font-size: var(--jf-text-sm); line-height: var(--jf-leading-normal); color: var(--jf-color-text-muted); }
.settings-row__control { flex: 1 1 15rem; min-width: 0; max-width: 100%; display: flex; flex-direction: column; gap: var(--jf-space-0-5); }
.settings-row--compact { flex-wrap: nowrap; }
.settings-row--compact > .settings-row__text { flex: 1 1 0; }
.settings-row--compact > .settings-row__control { flex: 0 0 auto; align-items: flex-end; }
.settings-row--stack { flex-direction: column; align-items: stretch; flex-wrap: nowrap; }
.settings-row--stack > * { flex: none; }
.settings-row__required, .settings-row__error { color: var(--jf-color-danger); }
.settings-row__error { font-size: var(--jf-text-sm); }
</style>

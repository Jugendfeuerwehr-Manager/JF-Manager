<template>
  <select v-model="category" class="category-select" :disabled="disabled" :data-open="!category || undefined">
    <option value="">Noch nicht zugeordnet</option>
    <optgroup v-for="group in REPORT_CATEGORY_GROUPS" :key="group.label" :label="group.label">
      <option v-for="option in group.options" :key="option.value" :value="option.value">{{ option.label }}</option>
    </optgroup>
  </select>
</template>

<script setup lang="ts">
import { REPORT_CATEGORY_GROUPS, type ReportCategory } from '@/types/servicebook'

defineProps<{ disabled?: boolean }>()
const category = defineModel<ReportCategory | ''>({ required: true })
</script>

<style scoped>
.category-select {
  width: 100%;
  min-height: var(--jf-touch-target, 44px);
  padding: 0 var(--jf-space-1);
  border: 1px solid var(--jf-color-border);
  border-radius: var(--jf-radius-md);
  background: var(--jf-color-card);
  color: var(--jf-color-text);
  font: inherit;
}
.category-select[data-open] { border-style: dashed; color: var(--jf-color-text-muted); }
.category-select:focus-visible { outline: var(--jf-focus-ring); }
</style>

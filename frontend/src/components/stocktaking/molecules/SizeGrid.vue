<template>
  <section class="size-grid">
    <header v-if="title" class="size-grid__head">
      <div class="size-grid__title">
        <h2>{{ title }}</h2>
        <span v-if="subtitle">{{ subtitle }}</span>
      </div>
      <span class="size-grid__total">{{ totalLabel }}</span>
    </header>
    <div class="size-grid__rows" :class="`size-grid__rows--${columns}`">
      <SizeStepper
        v-for="row in rows"
        :key="row.key"
        :label="row.label"
        :value="row.value"
        :hint="row.hint"
        :active="row.key === activeKey"
        :disabled="disabled"
        :stacked="columns === 2"
        @inc="emit('inc', row)"
        @dec="emit('dec', row)"
      />
    </div>
  </section>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import SizeStepper from '../atoms/SizeStepper.vue'
import type { SizeRow } from '@/types/stocktaking'

interface Props {
  rows: SizeRow[]
  title?: string
  subtitle?: string
  activeKey?: string | null
  columns?: 1 | 2
  disabled?: boolean
}
const props = withDefaults(defineProps<Props>(), { title: '', subtitle: '', activeKey: null, columns: 2, disabled: false })
const emit = defineEmits<{ inc: [row: SizeRow]; dec: [row: SizeRow] }>()

const totalLabel = computed(() => {
  const counted = props.rows.filter(row => row.value !== null)
  if (props.rows.length > 1) return `${counted.length}/${props.rows.length} Größen`
  return counted.length ? 'gezählt' : 'offen'
})
</script>

<style scoped>
.size-grid {
  background: var(--jf-color-card);
  border: 1px solid var(--jf-color-border);
  border-radius: var(--jf-radius-lg);
  padding: var(--jf-space-1-5);
  display: flex;
  flex-direction: column;
  gap: var(--jf-space-1-5);
}
.size-grid__head { display: flex; align-items: baseline; justify-content: space-between; gap: var(--jf-space-1); }
.size-grid__title { display: flex; flex-direction: column; min-width: 0; }
.size-grid__title h2 { margin: 0; font-size: var(--jf-text-lg); }
.size-grid__title span, .size-grid__total { font-size: var(--jf-text-sm); color: var(--jf-color-text-muted); }
.size-grid__total { font-weight: var(--jf-weight-semibold); white-space: nowrap; }
.size-grid__rows { display: grid; gap: var(--jf-space-1); }
.size-grid__rows--2 { grid-template-columns: repeat(2, minmax(0, 1fr)); }
.size-grid__rows--1 { grid-template-columns: minmax(0, 1fr); }
@media (min-width: 48rem) {
  .size-grid__rows--2 { grid-template-columns: repeat(4, minmax(0, 1fr)); }
}
</style>

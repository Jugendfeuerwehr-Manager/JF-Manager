<template>
  <div class="strip">
    <div class="strip__bar" aria-hidden="true">
      <span v-for="part in parts" :key="part.state" :class="`strip__part strip__part--${part.state}`" :style="{ flexGrow: part.count }"></span>
    </div>
    <ul>
      <li v-for="part in parts" :key="part.state">
        <span class="strip__key" :class="`strip__part--${part.state}`" aria-hidden="true"></span>
        {{ formatNumber(part.count) }} {{ ENTRY_LABELS[part.state] }} ({{ formatRate((100 * part.count) / counts.recorded) }})
      </li>
    </ul>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import type { AttendanceCounts } from '@/types/servicebook'
import { ENTRY_LABELS, formatNumber, type EntryState } from '@/utils/attendanceReport'
import { formatRate } from '@/utils/reportPeriod'

const props = defineProps<{ counts: AttendanceCounts }>()
const parts = computed(() =>
  ([
    { state: 'A', count: props.counts.present },
    { state: 'E', count: props.counts.excused },
    { state: 'F', count: props.counts.absent },
  ] satisfies { state: EntryState; count: number }[]).filter((part) => part.count > 0))
</script>

<style scoped>
.strip { display: flex; flex-direction: column; gap: var(--jf-space-1); }
.strip__bar { display: flex; gap: 2px; height: 1rem; }
.strip__part { flex-basis: 0; border-radius: 3px; }
.strip__part--A { background: var(--p-green-600); }
.strip__part--E { background: var(--p-amber-500); }
.strip__part--F { background: var(--p-red-800); }
ul { display: flex; flex-wrap: wrap; gap: var(--jf-space-0-5) var(--jf-space-2); margin: 0; padding: 0; list-style: none; font-size: var(--jf-text-sm); color: var(--jf-color-text-muted); }
li { display: inline-flex; align-items: center; gap: var(--jf-space-0-5); }
.strip__key { width: 0.75rem; height: 0.75rem; border-radius: 3px; }
</style>

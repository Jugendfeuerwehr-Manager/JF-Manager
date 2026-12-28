<template>
  <span class="mark" :class="`mark--${state}`">
    <span aria-hidden="true">{{ state === 'A' ? '' : state }}</span>
    <span class="sr-only">{{ ENTRY_LABELS[state] }}</span>
  </span>
</template>

<script setup lang="ts">
import { ENTRY_LABELS, type EntryState } from '@/utils/attendanceReport'

/** One entry in the attendance grid: a dot or a letter, never colour alone. */
defineProps<{ state: EntryState }>()
</script>

<style scoped>
.mark {
  display: inline-grid;
  place-items: center;
  width: 1.5rem;
  height: 1.5rem;
  border-radius: 6px;
  font-size: var(--jf-text-xs);
  font-weight: var(--jf-weight-bold);
}
.mark--A::before { content: ''; width: 0.75rem; height: 0.75rem; border-radius: 50%; background: var(--jf-color-success); }
.mark--A > [aria-hidden] { display: none; }
.mark--E { color: var(--jf-color-warning); }
.mark--F { background: var(--jf-color-danger-surface); color: var(--jf-color-danger); }
.sr-only { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); white-space: nowrap; }
</style>

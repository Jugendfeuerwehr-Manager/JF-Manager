<script setup lang="ts">
/** "16 dabei · 7 ohne Antwort" in lists of exercises, straight to the participants. */
import { computed } from 'vue'
import type { AttendanceCounts } from '@/api/participation'

const props = defineProps<{ sessionId: number, title: string, counts: AttendanceCounts }>()

const text = computed(() => {
  const { mode, coming, open, waiting, places } = props.counts
  const parts = [mode === 'opt_out' || places === null ? `${coming} dabei` : `${coming} von ${places} Plätzen belegt`]
  if (waiting) parts.push(mode === 'assignment' ? `${waiting} beworben` : `${waiting} auf der Warteliste`)
  if (open) parts.push(`${open} ohne Antwort`)
  return parts.join(' · ')
})
</script>

<template>
  <router-link :to="{ name: 'training-participation', params: { id: sessionId } }" class="attendance-link" :aria-label="`Teilnahme ${title}: ${text}`">
    <i class="pi pi-users" aria-hidden="true"></i>{{ text }}
  </router-link>
</template>

<style scoped>
.attendance-link { display: inline-flex; align-items: center; gap: var(--jf-space-0-5); align-self: flex-start; min-height: var(--jf-touch-target); color: var(--jf-color-primary); font-size: var(--jf-text-sm); font-weight: var(--jf-weight-semibold); text-decoration: none; }
.attendance-link:hover { text-decoration: underline; }
.attendance-link:focus-visible { outline: var(--jf-focus-ring); border-radius: var(--jf-radius-sm); }
</style>

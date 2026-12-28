<template><StatusBadge :label="saved ? `${LOOK[result].label}, gespeichert` : LOOK[result].label" :severity="LOOK[result].severity" /></template>

<script setup lang="ts">
import StatusBadge, { type StatusSeverity } from '@/components/common/StatusBadge.vue'
import type { SerialResult } from '@/utils/serialInspection'

defineProps<{ result: SerialResult; saved?: boolean }>()
const LOOK: Record<SerialResult, { label: string; severity: StatusSeverity }> = {
  open: { label: 'Offen', severity: 'neutral' },
  passed: { label: 'Bestanden', severity: 'success' },
  failed: { label: 'Nicht bestanden', severity: 'danger' },
}
</script>

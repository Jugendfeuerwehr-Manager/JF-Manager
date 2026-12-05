<template>
  <StatusBadge :label="label" :severity="bucketSeverity[bucket]" :icon="bucketIcon[bucket]" />
</template>

<script setup lang="ts">
import { computed } from 'vue'
import StatusBadge from '@/components/common/StatusBadge.vue'
import type { DueBucket } from '@/types/equipment'
import { bucketIcon, bucketSeverity, dueLabel } from '@/utils/equipmentDue'

const props = defineProps<{ date: string; bucket: DueBucket }>()
const label = computed(() => dueLabel(props.date))
</script>

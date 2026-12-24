<template>
  <span class="restricted-badge" :title="iconOnly ? RESTRICTED_LABEL : undefined">
    <i class="pi pi-eye-slash" :aria-hidden="!iconOnly" :role="iconOnly ? 'img' : undefined" :aria-label="iconOnly ? RESTRICTED_LABEL : undefined"></i>
    <template v-if="!iconOnly">{{ RESTRICTED_LABEL }}</template>
  </span>
</template>

<script setup lang="ts">
/** Marks a service that only selected staff and planners can see (issue #57). */
import { RESTRICTED_LABEL } from '@/utils/duties'

defineProps<{ iconOnly?: boolean }>()
</script>

<style scoped>
.restricted-badge { display: inline-flex; align-items: center; gap: var(--jf-space-0-5); padding: 2px var(--jf-space-1); border: 1px solid var(--jf-color-border); border-radius: 999px; color: var(--jf-color-text-muted); font-size: var(--jf-text-xs); font-weight: var(--jf-weight-semibold); line-height: 1.5; white-space: nowrap; }
</style>

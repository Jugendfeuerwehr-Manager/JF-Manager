<template>
  <span class="level-icons" :class="{ 'level-icons--active': level !== 'none' }" aria-hidden="true">
    <i v-if="level === 'none'" class="pi pi-eye-slash" />
    <i v-else-if="level === 'custom'" class="pi pi-sliders-h" />
    <template v-else>
      <i class="pi pi-eye" />
      <i v-if="level !== 'view'" class="pi pi-pencil" />
      <i v-if="level === 'all'" class="pi pi-trash" />
    </template>
  </span>
</template>

<script setup lang="ts">
import type { SelectedLevel } from '@/utils/permissionMatrix'

/** Eye, pencil and bin: what a level includes. The word next to it carries the meaning. */
defineProps<{ level: SelectedLevel }>()
</script>

<style scoped>
.level-icons { display: inline-flex; align-items: center; gap: 4px; flex-shrink: 0; color: var(--jf-color-text-muted); }
.level-icons--active { color: inherit; }
.level-icons i { font-size: 1rem; }
</style>

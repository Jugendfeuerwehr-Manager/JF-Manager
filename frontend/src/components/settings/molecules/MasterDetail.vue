<template>
  <div class="master-detail" :class="{ 'master-detail--split': split }">
    <section v-if="split || !open" class="master-detail__list" :aria-label="listLabel"><slot name="list" /></section>
    <section v-if="split || open" class="master-detail__detail"><slot name="detail" /></section>
  </div>
</template>

<script setup lang="ts">
/** List and entry side by side; on phones one after the other. */
defineProps<{
  /** An entry is chosen by the address. */
  open: boolean
  split: boolean
  listLabel: string
}>()
</script>

<style scoped>
.master-detail { min-width: 0; }
.master-detail__list, .master-detail__detail { display: flex; flex-direction: column; gap: var(--jf-space-2); min-width: 0; }
.master-detail--split { display: grid; grid-template-columns: minmax(16rem, 20rem) minmax(0, 1fr); gap: var(--jf-space-3); align-items: start; }
/* Beside the entry the list is narrow: labels go below the name and no arrow is needed. */
.master-detail--split .master-detail__list :deep(.entry-list__item) { flex-wrap: wrap; padding-block: var(--jf-space-1-5); }
.master-detail--split .master-detail__list :deep(.entry-list__text) { flex-basis: calc(100% - 2.25rem - var(--jf-space-1-5)); }
.master-detail--split .master-detail__list :deep(.entry-list__item > .status-badge) { margin-left: calc(2.25rem + var(--jf-space-1-5)); }
.master-detail--split .master-detail__list :deep(.entry-list__chevron) { display: none; }
</style>

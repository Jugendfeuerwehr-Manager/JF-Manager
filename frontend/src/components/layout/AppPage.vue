<template>
  <div class="app-page">
    <slot />
  </div>
</template>

<script setup lang="ts">
/**
 * The frame of every page inside the app shell.
 *
 * Width and outer padding come from AppLayout (`.layout-content`), never from the
 * page itself, so the header sits in the same place on every page and does not
 * jump between a list and its detail view. AppPage only sets the vertical rhythm
 * between header, toolbars and content blocks.
 */
</script>

<style scoped>
.app-page {
  display: flex;
  flex-direction: column;
  gap: var(--jf-space-3);
  min-width: 0;
}

@media (max-width: 768px) {
  .app-page {
    gap: var(--jf-space-2);
  }
}
</style>

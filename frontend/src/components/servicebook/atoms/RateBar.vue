<template>
  <span class="rate-bar" aria-hidden="true"><span :style="{ width: `${rate ?? 0}%` }"></span></span>
</template>

<script setup lang="ts">
/** Decoration next to a rate written as a number. */
defineProps<{ rate: number | null }>()
</script>

<style scoped>
.rate-bar { display: block; min-width: 3.5rem; height: 0.5rem; border-radius: 4px; background: var(--jf-color-border); overflow: hidden; }
.rate-bar > span { display: block; height: 100%; border-radius: 4px; background: var(--jf-color-primary); }
</style>

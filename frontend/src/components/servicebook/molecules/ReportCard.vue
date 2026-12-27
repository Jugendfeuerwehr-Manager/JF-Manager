<template>
  <section class="report-card" :aria-labelledby="id">
    <div class="report-card__head">
      <div>
        <h2 :id="id">{{ title }}</h2>
        <p v-if="subtitle">{{ subtitle }}</p>
      </div>
      <slot name="actions" />
    </div>
    <slot />
  </section>
</template>

<script setup lang="ts">
import { useId } from 'vue'

defineProps<{ title: string; subtitle?: string }>()
const id = useId()
</script>

<style scoped>
.report-card { display: flex; flex-direction: column; gap: var(--jf-space-2); min-width: 0; padding: var(--jf-space-2) var(--jf-space-3); border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-lg); background: var(--jf-color-card); }
.report-card__head { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: var(--jf-space-1-5); }
h2 { margin: 0; font-size: var(--jf-text-lg); }
p { margin: 0; font-size: var(--jf-text-sm); color: var(--jf-color-text-muted); }
@media (max-width: 640px) { .report-card { padding: var(--jf-space-2); } }
</style>

<template>
  <section class="settings-card" :aria-labelledby="headingId">
    <header class="settings-card__head">
      <div class="settings-card__text">
        <h2 :id="headingId">{{ title }}</h2>
        <p v-if="description">{{ description }}</p>
      </div>
      <slot name="actions" />
    </header>
    <slot />
  </section>
</template>

<script setup lang="ts">
import { useId } from 'vue'

/** Card with a heading for people, roles and departments. */
withDefaults(defineProps<{ title: string; description?: string }>(), { description: '' })
const headingId = useId()
</script>

<style scoped>
.settings-card { display: flex; flex-direction: column; gap: var(--jf-space-1-5); min-width: 0; padding: var(--jf-space-2); border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-lg); background: var(--jf-color-card); box-shadow: var(--jf-shadow-sm); }
.settings-card__head { display: flex; flex-wrap: wrap; align-items: flex-start; gap: var(--jf-space-1) var(--jf-space-2); }
.settings-card__text { flex: 1 1 12rem; min-width: 0; }
h2 { margin: 0; font-size: var(--jf-text-lg); font-weight: var(--jf-weight-semibold); line-height: var(--jf-leading-tight); }
p { margin: 2px 0 0; color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); }
</style>

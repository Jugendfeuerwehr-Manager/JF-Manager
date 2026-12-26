<template>
  <section class="settings-block" :class="{ 'settings-block--wide': wide }" :aria-labelledby="headingId">
    <header class="settings-block__head">
      <h2 :id="headingId">{{ title }}</h2>
      <p>{{ description }}</p>
    </header>
    <div class="settings-block__card">
      <slot></slot>
      <footer v-if="$slots.footer" class="settings-block__footer"><slot name="footer"></slot></footer>
    </div>
  </section>
</template>

<script setup lang="ts">
import { useId } from 'vue'

/** A block of settings: what it is about on the left, the card with the settings on the right. */
interface Props {
  title: string
  description: string
  /** Kept for callers; the title already names the block. */
  icon?: string
  /** Heading above the card, for tables that need the whole width. */
  wide?: boolean
}

defineProps<Props>()
const headingId = useId()
</script>

<style scoped>
.settings-block { display: grid; gap: var(--jf-space-1-5) var(--jf-space-4); min-width: 0; }
.settings-block__head { min-width: 0; padding: 0 var(--jf-space-0-5); }
.settings-block h2 { margin: 0; font-size: var(--jf-text-lg); font-weight: var(--jf-weight-semibold); line-height: var(--jf-leading-tight); }
.settings-block__head p { margin: var(--jf-space-0-5) 0 0; font-size: var(--jf-text-sm); line-height: var(--jf-leading-normal); color: var(--jf-color-text-muted); }
.settings-block__card {
  min-width: 0;
  padding: var(--jf-space-1-5) var(--jf-space-3);
  border: 1px solid var(--jf-color-border);
  border-radius: var(--jf-radius-lg);
  background: var(--jf-color-card);
  box-shadow: var(--jf-shadow-sm);
}
.settings-block__footer { padding: var(--jf-space-1-5) 0; }
@media (min-width: 1200px) {
  .settings-block:not(.settings-block--wide) { grid-template-columns: minmax(12rem, 16rem) minmax(0, 1fr); align-items: start; }
  .settings-block:not(.settings-block--wide) .settings-block__head { padding-top: var(--jf-space-1-5); }
}
@media (max-width: 480px) {
  .settings-block__card { padding: var(--jf-space-1) var(--jf-space-2); }
}
</style>

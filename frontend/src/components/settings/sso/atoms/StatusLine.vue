<!-- One checked point: symbol, word and explanation, never colour alone. -->
<script setup lang="ts">
export type LineStatus = 'ok' | 'error' | 'warning' | 'optional'

defineProps<{ status: LineStatus; title: string }>()

const LOOK: Record<LineStatus, { icon: string; word: string }> = {
  ok: { icon: 'pi pi-check-circle', word: 'In Ordnung' },
  error: { icon: 'pi pi-times-circle', word: 'Fehler' },
  warning: { icon: 'pi pi-exclamation-triangle', word: 'Hinweis' },
  optional: { icon: 'pi pi-info-circle', word: 'Nicht vorhanden' },
}
</script>

<template>
  <li class="status-line" :class="`status-line--${status}`">
    <i :class="LOOK[status].icon" aria-hidden="true"></i>
    <div>
      <strong>{{ title }}</strong> <span class="status-line__word">{{ LOOK[status].word }}</span>
      <div v-if="$slots.default" class="status-line__text"><slot /></div>
    </div>
  </li>
</template>

<style scoped>
.status-line { display: flex; gap: var(--jf-space-1); align-items: flex-start; list-style: none; }
.status-line i { margin-top: .2rem; }
.status-line__word { font-size: var(--jf-text-xs); }
.status-line__text { font-size: var(--jf-text-sm); color: var(--jf-color-text-muted); }
.status-line--ok i, .status-line--ok .status-line__word { color: var(--jf-color-success); }
.status-line--error i, .status-line--error .status-line__word { color: var(--jf-color-danger); }
.status-line--warning i, .status-line--warning .status-line__word { color: var(--jf-color-warning); }
.status-line--optional i, .status-line--optional .status-line__word { color: var(--jf-color-info); }
</style>

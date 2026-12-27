<template>
  <dl class="tiles">
    <div v-for="tile in tiles" :key="tile.label" class="tile">
      <dt>{{ tile.label }}</dt>
      <dd class="tile__value">{{ tile.value }}</dd>
      <dd v-if="tile.hint" class="tile__hint">{{ tile.hint }}</dd>
    </div>
  </dl>
</template>

<script setup lang="ts">
export interface ReportTile {
  label: string
  value: string
  hint?: string
}

defineProps<{ tiles: ReportTile[] }>()
</script>

<style scoped>
.tiles { display: grid; grid-template-columns: repeat(auto-fit, minmax(8rem, 1fr)); gap: var(--jf-space-1-5); margin: 0; }
.tile { padding: var(--jf-space-1-5) var(--jf-space-2); border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-lg); background: var(--jf-color-card); }
dt { font-size: var(--jf-text-sm); color: var(--jf-color-text-muted); }
dd { margin: 0; }
.tile__value { font-size: var(--jf-text-xl); font-weight: var(--jf-weight-bold); color: var(--jf-color-text); }
.tile__hint { font-size: var(--jf-text-xs); color: var(--jf-color-text-muted); }
</style>

<template>
  <button
    type="button"
    class="copy"
    :title="row ? 'M, W, D kopieren' : 'Wert kopieren'"
    :aria-label="row ? 'Zeile kopieren' : `${value ?? 0} kopieren`"
    @click="copy"
  >
    <span v-if="!row">{{ value ?? 0 }}</span>
    <i :class="copied ? 'pi pi-check' : row ? 'pi pi-clone' : 'pi pi-copy'" aria-hidden="true"></i>
  </button>
</template>

<script setup lang="ts">
import { ref } from 'vue'

/** ``row`` copies several values tab-separated, for consecutive fields or a spreadsheet. */
const props = defineProps<{ value?: number | null; row?: number[] }>()
const copied = ref(false)

async function copy() {
  await navigator.clipboard.writeText(props.row ? props.row.join('\t') : String(props.value ?? 0))
  copied.value = true
  setTimeout(() => (copied.value = false), 1200)
}
</script>

<style scoped>
.copy {
  display: inline-flex;
  align-items: center;
  gap: 0.4rem;
  min-height: var(--jf-touch-target, 44px);
  padding: 0 0.5rem;
  border: 1px solid transparent;
  border-radius: var(--jf-radius-sm);
  background: none;
  color: inherit;
  font: inherit;
  font-variant-numeric: tabular-nums;
  cursor: pointer;
}
.copy:hover, .copy:focus-visible { border-color: var(--jf-color-border); background: var(--jf-color-ground); }
.copy:focus-visible { outline: var(--jf-focus-ring); }
.copy i { font-size: 0.75rem; color: var(--jf-color-text-muted); }
</style>

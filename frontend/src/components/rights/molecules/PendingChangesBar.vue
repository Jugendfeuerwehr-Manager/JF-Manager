<template>
  <div class="pending-bar" role="status" aria-live="polite">
    <div class="pending-text">
      <strong>{{ title }}</strong>
      <span v-for="item in visibleItems" :key="item">{{ item }}</span>
      <span v-if="items.length > maxItems">… und {{ items.length - maxItems }} weitere</span>
    </div>
    <div class="pending-actions">
      <Button label="Verwerfen" severity="secondary" outlined :disabled="saving" @click="emit('discard')" />
      <Button label="Speichern" icon="pi pi-check" :loading="saving" :disabled="disabled" @click="emit('save')" />
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import Button from 'primevue/button'

interface Props {
  title: string
  items: string[]
  saving?: boolean
  disabled?: boolean
  maxItems?: number
}

const props = withDefaults(defineProps<Props>(), { saving: false, disabled: false, maxItems: 6 })
const emit = defineEmits<{ save: []; discard: [] }>()
const visibleItems = computed(() => props.items.slice(0, props.maxItems))
</script>

<style scoped>
.pending-bar {
  position: sticky;
  bottom: var(--jf-space-2);
  z-index: 2;
  display: flex;
  flex-wrap: wrap;
  gap: var(--jf-space-2);
  align-items: center;
  justify-content: space-between;
  margin-top: var(--jf-space-2);
  padding: var(--jf-space-2) var(--jf-space-3);
  border: 1px solid var(--jf-color-warning);
  border-radius: var(--jf-radius-lg);
  background: var(--jf-color-warning-surface);
  box-shadow: var(--jf-shadow-md);
}
.pending-text { display: flex; flex-direction: column; gap: var(--jf-space-0-5); font-size: var(--jf-text-sm); }
.pending-text strong { font-size: var(--jf-text-md); }
.pending-actions { display: flex; gap: var(--jf-space-1); flex-wrap: wrap; }
</style>

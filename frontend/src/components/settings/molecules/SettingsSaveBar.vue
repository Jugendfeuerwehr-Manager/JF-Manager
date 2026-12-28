<template>
  <Transition name="save-bar">
    <div v-if="visible" class="save-bar" role="status" aria-live="polite">
      <div class="save-bar__text">
        <strong>{{ title }}</strong>
        <span v-for="item in shown" :key="item">{{ item }}</span>
        <span v-if="items.length > shown.length">… und {{ items.length - shown.length }} weitere</span>
      </div>
      <div class="save-bar__actions">
        <Button label="Verwerfen" severity="secondary" outlined :disabled="saving" @click="emit('discard')" />
        <Button label="Speichern" icon="pi pi-check" :loading="saving" :disabled="disabled" @click="emit('save')" />
      </div>
    </div>
  </Transition>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import Button from 'primevue/button'

/** The one place to save or discard changes in the settings; it only appears when there are some. */
interface Props {
  visible: boolean
  title: string
  items?: string[]
  saving?: boolean
  disabled?: boolean
  maxItems?: number
}

const props = withDefaults(defineProps<Props>(), { items: () => [], saving: false, disabled: false, maxItems: 5 })
const emit = defineEmits<{ save: []; discard: [] }>()
const shown = computed(() => props.items.slice(0, props.maxItems))
</script>

<style scoped>
.save-bar {
  position: sticky;
  bottom: var(--jf-space-2);
  z-index: 5;
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: var(--jf-space-1-5) var(--jf-space-3);
  padding: var(--jf-space-1-5) var(--jf-space-2);
  border: 1px solid var(--jf-color-border);
  border-radius: var(--jf-radius-lg);
  background: var(--jf-color-card);
  box-shadow: var(--jf-shadow-lg);
}
.save-bar__text { flex: 1 1 14rem; min-width: 0; display: flex; flex-direction: column; font-size: var(--jf-text-sm); color: var(--jf-color-text-muted); }
.save-bar__text strong { color: var(--jf-color-text); font-size: var(--jf-text-md); }
.save-bar__actions { display: flex; gap: var(--jf-space-1); }
.save-bar__actions :deep(.p-button) { min-height: var(--jf-touch-target); }
.save-bar-enter-active, .save-bar-leave-active { transition: opacity var(--jf-duration), transform var(--jf-duration); }
.save-bar-enter-from, .save-bar-leave-to { opacity: 0; transform: translateY(0.5rem); }

/* Below the desktop width the quick navigation covers the lower edge of the window. */
@media (max-width: 1023px) {
  .save-bar { bottom: calc(68px + var(--jf-space-1) + env(safe-area-inset-bottom, 0px)); }
}
@media (max-width: 480px) {
  .save-bar__actions { flex: 1 1 100%; }
  .save-bar__actions :deep(.p-button) { flex: 1; }
}
</style>

<template>
  <AppDialog :visible="open" kind="short" :header="title" :closable="!busy" :style="{ width: '30rem' }" @update:visible="emit('close')">
    <div class="adm-confirm__text">
      <slot />
      <p v-if="error" class="adm-confirm__error" role="alert">{{ error }}</p>
    </div>
    <template #footer>
      <AdmButton variant="ghost" :disabled="busy" @click="emit('close')">Abbrechen</AdmButton>
      <AdmButton variant="danger" icon="pi pi-trash" :loading="busy" :disabled="disabled" @click="emit('confirm')">{{ confirmLabel }}</AdmButton>
    </template>
  </AppDialog>
</template>

<script setup lang="ts">
import AppDialog from '@/components/common/AppDialog.vue'
import AdmButton from '../atoms/AdmButton.vue'

/** Deletion that first shows its consequences. A plain yes/no question uses `askConfirmation`. */
interface Props {
  open: boolean
  title: string
  confirmLabel?: string
  busy?: boolean
  error?: string | null
  /** Keeps the confirm button inactive, e.g. while the consequences load or when they block. */
  disabled?: boolean
}

withDefaults(defineProps<Props>(), { confirmLabel: 'Löschen', busy: false, error: null, disabled: false })
const emit = defineEmits<{
  (e: 'close'): void
  (e: 'confirm'): void
}>()
</script>

<style scoped>
.adm-confirm__text {
  display: flex;
  flex-direction: column;
  gap: var(--jf-space-1);
  font-size: var(--jf-text-sm);
  color: var(--jf-color-text-muted);
}

.adm-confirm__text :deep(p) {
  margin: 0;
}

.adm-confirm__error {
  margin: 0;
  padding: var(--jf-space-1) var(--jf-space-1-5);
  border-radius: var(--jf-radius-md);
  background: var(--jf-color-danger-surface);
  color: var(--jf-color-danger);
}
</style>

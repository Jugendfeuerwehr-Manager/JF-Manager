<template>
  <dialog ref="dialog" class="adm-confirm" :aria-labelledby="titleId" @close="emit('close')">
    <form class="adm-confirm__body" @submit.prevent="emit('confirm')">
      <h2 :id="titleId">{{ title }}</h2>
      <div class="adm-confirm__text"><slot /></div>
      <p v-if="error" class="adm-confirm__error" role="alert">{{ error }}</p>
      <div class="adm-confirm__actions">
        <AdmButton variant="ghost" @click="close">Abbrechen</AdmButton>
        <AdmButton variant="danger" type="submit" icon="pi pi-trash" :loading="busy" :disabled="disabled">{{ confirmLabel }}</AdmButton>
      </div>
    </form>
  </dialog>
</template>

<script setup lang="ts">
import { onMounted, ref, watch } from 'vue'
import AdmButton from '../atoms/AdmButton.vue'

interface Props {
  open: boolean
  title: string
  confirmLabel?: string
  busy?: boolean
  error?: string | null
  /** Keeps the confirm button inactive, e.g. while the consequences load or when they block. */
  disabled?: boolean
}

const props = withDefaults(defineProps<Props>(), { confirmLabel: 'Löschen', busy: false, error: null, disabled: false })
const emit = defineEmits<{
  (e: 'close'): void
  (e: 'confirm'): void
}>()

const dialog = ref<HTMLDialogElement | null>(null)
const titleId = `adm-confirm-${Math.random().toString(36).slice(2, 8)}`

function sync(open: boolean) {
  if (!dialog.value) return
  if (!open) return dialog.value.open && dialog.value.close()
  if (!dialog.value.open) dialog.value.showModal()
}

function close() {
  dialog.value?.close()
}

watch(() => props.open, sync)
onMounted(() => sync(props.open))
</script>

<style scoped>
.adm-confirm {
  width: min(30rem, calc(100vw - 2rem));
  padding: 0;
  border: 1px solid var(--jf-color-border);
  border-radius: var(--jf-radius-lg);
  background: var(--jf-color-card);
  color: var(--jf-color-text);
}

.adm-confirm::backdrop {
  background: var(--jf-color-backdrop);
}

.adm-confirm__body {
  display: flex;
  flex-direction: column;
  gap: var(--jf-space-1-5);
  padding: var(--jf-space-3);
}

.adm-confirm__body h2 {
  margin: 0;
  font-size: var(--jf-text-lg);
}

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

.adm-confirm__actions {
  display: flex;
  flex-wrap: wrap;
  justify-content: flex-end;
  gap: var(--jf-space-1);
}
</style>

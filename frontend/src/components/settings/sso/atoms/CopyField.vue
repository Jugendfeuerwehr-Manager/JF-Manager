<!-- A value to enter at the identity provider, with a button to copy it. -->
<script setup lang="ts">
import { ref } from 'vue'
import Button from 'primevue/button'

const props = defineProps<{ id: string; label: string; value: string; hint?: string }>()
const status = ref('')

async function copy() {
  try {
    await navigator.clipboard.writeText(props.value)
    status.value = `${props.label} kopiert.`
  } catch {
    status.value = 'Kopieren nicht möglich. Bitte den Wert markieren und von Hand kopieren.'
  }
}
</script>

<template>
  <div class="copy-field">
    <label :for="id">{{ label }}</label>
    <div class="copy-field__row">
      <input :id="id" :value="value" type="text" readonly :aria-describedby="hint ? `${id}_hint` : undefined" />
      <Button type="button" icon="pi pi-copy" severity="secondary" outlined :aria-label="`${label} kopieren`" @click="copy" />
    </div>
    <small v-if="hint" :id="`${id}_hint`">{{ hint }}</small>
    <small class="copy-field__status" role="status">{{ status }}</small>
  </div>
</template>

<style scoped>
.copy-field { display: flex; flex-direction: column; gap: var(--jf-space-0-5); min-width: 0; }
.copy-field label { font-size: var(--jf-text-sm); font-weight: var(--jf-weight-semibold); }
.copy-field small { color: var(--jf-color-text-muted); }
.copy-field__status:empty { display: none; }
.copy-field__row { display: flex; gap: var(--jf-space-1); }
.copy-field__row input {
  flex: 1;
  min-width: 0;
  min-height: 44px;
  padding: .5rem .75rem;
  border: 1px solid var(--p-form-field-border-color);
  border-radius: 6px;
  background: var(--p-form-field-background);
  color: var(--p-form-field-color);
  font: inherit;
}
.copy-field__row :deep(.p-button) { min-width: 44px; min-height: 44px; }
</style>

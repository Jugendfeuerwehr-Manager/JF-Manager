<template>
  <AppDialog kind="short" v-model:visible="visible" header="Mittlere Taste wählen" :style="{ width: 'min(28rem, calc(100vw - 2rem))' }" @show="reset">
    <p class="hint">Dieses Modul liegt in der unteren Leiste immer in der Mitte. Die Auswahl gilt für dein Konto auf allen Geräten.</p>
    <fieldset class="group" :disabled="saving">
      <legend class="sr-only">Vorschlag</legend>
      <label class="option"><input type="radio" name="quick-module" v-model="picked" value="" /><i class="pi pi-star" aria-hidden="true"></i><span>Automatisch<small v-if="standard">zurzeit {{ standard.label }}</small></span></label>
    </fieldset>
    <fieldset v-for="area in choices" :key="area.id" class="group" :disabled="saving">
      <legend>{{ area.label }}</legend>
      <label v-for="item in area.items" :key="item.to" class="option"><input type="radio" name="quick-module" v-model="picked" :value="item.to" /><i :class="item.icon" aria-hidden="true"></i><span>{{ item.label }}</span></label>
    </fieldset>
    <template #footer>
      <p v-if="error" class="error" role="alert">{{ error }}</p>
      <Button label="Abbrechen" severity="secondary" text @click="visible = false" />
      <Button label="Übernehmen" :loading="saving" @click="save" />
    </template>
  </AppDialog>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import Button from 'primevue/button'
import AppDialog from '@/components/common/AppDialog.vue'
import { useQuickModule } from '@/composables/useQuickModule'
import { getApiErrorMessage } from '@/utils/apiError'

const visible = defineModel<boolean>('visible', { required: true })
const { choices, standard, chosen, choose } = useQuickModule()
const saving = ref(false)
const error = ref('')

const picked = ref('')

function reset() {
  error.value = ''
  picked.value = chosen.value?.to ?? ''
}

async function save() {
  saving.value = true
  error.value = ''
  try {
    await choose(picked.value)
    visible.value = false
  } catch (e) {
    error.value = getApiErrorMessage(e, 'Die Auswahl konnte nicht gespeichert werden.')
  } finally {
    saving.value = false
  }
}
</script>

<style scoped>
.hint { margin: 0 0 var(--jf-space-1); color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); }
.error { flex: 1; margin: 0; color: var(--jf-color-danger); font-size: var(--jf-text-sm); }
.group { min-width: 0; margin: 0; padding: 0; border: 0; }
.group legend { padding: var(--jf-space-1-5) 0 var(--jf-space-0-5); font-size: var(--jf-text-sm); font-weight: var(--jf-weight-bold); }
.option { display: flex; align-items: center; gap: var(--jf-space-1-5); min-height: var(--jf-touch-target); padding: 0 var(--jf-space-1); border-radius: var(--jf-radius-md); cursor: pointer; }
.option:hover { background: var(--surface-hover); }
.option:has(input:checked) { background: var(--jf-color-selected); color: var(--jf-color-selected-text); font-weight: var(--jf-weight-semibold); }
.option:has(input:focus-visible) { outline: var(--jf-focus-ring); outline-offset: -2px; }
.option input { flex: none; width: 1.125rem; height: 1.125rem; margin: 0; accent-color: var(--jf-color-primary); }
.option i { flex: none; width: 1.25rem; text-align: center; }
.option small { display: block; color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); font-weight: var(--jf-weight-medium); }
.sr-only { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); white-space: nowrap; }
</style>

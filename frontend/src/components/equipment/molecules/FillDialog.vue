<template>
  <AppDialog kind="short" :visible="visible" :header="`${assets.length === 1 ? assetLabel(assets[0]!) : `${assets.length} Flaschen`} füllen`" :style="{ width: 'min(26rem, 96vw)' }" @update:visible="emit('update:visible', $event)">
    <form class="form" @submit.prevent="save">
      <label class="field">Fülldruck in bar<InputNumber v-model="pressure" :min="1" :max="500" show-buttons :step="10" /></label>
      <div class="field">Sichtprüfung vor dem Füllen<SegmentedControl v-model="visual" :options="options" label="Sichtprüfung" /></div>
      <label class="field">{{ visual === 'bad' ? 'Was ist nicht in Ordnung?' : 'Bemerkung' }}<InputText v-model="notes" maxlength="120" :required="visual === 'bad'" /></label>
      <p v-if="visual === 'bad'" class="muted">Die Flasche wird gesperrt, die Werkstatt bekommt einen Auftrag.</p>
      <p v-if="store.error" class="error" role="alert">{{ store.error }}</p>
      <Button type="submit" label="Füllung eintragen" icon="pi pi-check" :disabled="!pressure || (visual === 'bad' && !notes.trim())" :loading="store.busy" />
    </form>
  </AppDialog>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import Button from 'primevue/button'
import AppDialog from '@/components/common/AppDialog.vue'
import InputNumber from 'primevue/inputnumber'
import InputText from 'primevue/inputtext'
import SegmentedControl, { type SegmentedOption } from '@/components/common/SegmentedControl.vue'
import { useWorkPackagesStore } from '@/stores/workPackages'
import type { AssetRef } from '@/types/equipment'
import { assetLabel } from '@/utils/workPackages'

const props = defineProps<{ visible: boolean; assets: AssetRef[] }>()
const emit = defineEmits<{ 'update:visible': [visible: boolean]; done: [] }>()
const store = useWorkPackagesStore()
const pressure = ref<number | null>(300)
const visual = ref<'ok' | 'bad'>('ok')
const notes = ref('')
const options: SegmentedOption<'ok' | 'bad'>[] = [{ value: 'ok', label: 'In Ordnung' }, { value: 'bad', label: 'Nicht in Ordnung' }]

async function save() {
  if (!pressure.value) return
  const saved = await store.addFills({ assets: props.assets.map((asset) => asset.id), pressure: pressure.value, visual_ok: visual.value === 'ok', notes: notes.value.trim() })
  if (!saved) return
  emit('done')
  emit('update:visible', false)
}
</script>

<style scoped>
.form, .field { display: grid; grid-template-columns: minmax(0, 1fr); gap: var(--jf-space-0-5); }
.form { gap: var(--jf-space-2); }
.field { font-size: var(--jf-text-sm); font-weight: var(--jf-weight-semibold); }
.muted { margin: 0; color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); }
.error { margin: 0; color: var(--jf-color-danger); font-size: var(--jf-text-sm); }
</style>

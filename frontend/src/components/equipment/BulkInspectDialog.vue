<template>
  <AppDialog
    :visible="visible"
    :header="`Prüfungen erfassen · ${assets.length} ${assets.length === 1 ? 'Stück' : 'Stücke'}`"
    :style="{ width: 'min(60rem, 98vw)' }"
    :breakpoints="{ '760px': '100vw' }"
    @update:visible="emit('update:visible', $event)"
  >
    <StateView v-if="state" :kind="state" @retry="load" />
    <form v-else :id="formId" class="form" @submit.prevent="save">
      <div class="meta">
        <label class="field"><span>Prüfdatum</span><InputText v-model="date" type="date" required /></label>
        <label class="field"><span>Prüfstelle</span><InputText v-model="place" placeholder="optional, z. B. Gerätehaus" maxlength="100" /></label>
        <label class="check"><Checkbox v-model="markDefect" binary input-id="bulk-mark-defect" /><span>Stücke mit Mängeln auf „defekt“ setzen</span></label>
      </div>
      <InspectionBatchTable v-model:entries="entries" />
      <Message v-if="errors.length" severity="warn" :closable="false">
        {{ errors.length }} nicht erfasst: {{ errors.slice(0, 3).join('; ') }}<template v-if="errors.length > 3"> …</template>
      </Message>
    </form>
    <template #footer>
      <Button label="Abbrechen" text severity="secondary" @click="emit('update:visible', false)" />
      <Button type="submit" :form="formId" :label="`${items.length} Prüfungen speichern`" icon="pi pi-check" :disabled="!items.length" :loading="busy" />
    </template>
  </AppDialog>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import Button from 'primevue/button'
import Checkbox from 'primevue/checkbox'
import AppDialog from '@/components/common/AppDialog.vue'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import { useToast } from 'primevue/usetoast'
import StateView, { stateForError, type StateKind } from '@/components/common/StateView.vue'
import InspectionBatchTable from '@/components/equipment/InspectionBatchTable.vue'
import { equipmentApi } from '@/api/equipment'
import type { Asset, BatchEntry } from '@/types/equipment'
import { classifyApiError, getApiErrorMessage } from '@/utils/apiError'
import { entryFor, readyItems } from '@/utils/inspectionBatch'

const props = defineProps<{ visible: boolean; assets: Asset[] }>()
const emit = defineEmits<{ 'update:visible': [value: boolean]; done: [] }>()
const toast = useToast()
const formId = `bulk-inspect-${Math.random().toString(36).slice(2, 8)}`
const state = ref<StateKind | null>('loading')
const entries = ref<BatchEntry[]>([])
const date = ref(new Date().toISOString().slice(0, 10))
const place = ref('')
const markDefect = ref(true)
const busy = ref(false)
const errors = ref<string[]>([])
const items = computed(() => readyItems(entries.value))

async function load() {
  state.value = 'loading'
  try {
    const rows = (await equipmentApi.batchRows(props.assets.map((a) => a.id))).data
    entries.value = rows.map((row) => entryFor(row))
    state.value = null
  } catch (error) {
    state.value = stateForError(classifyApiError(error))
  }
}

async function save() {
  busy.value = true
  errors.value = []
  try {
    const { data } = await equipmentApi.inspectBatch({ date: date.value, place: place.value, mark_defect: markDefect.value, items: items.value })
    const names = new Map(entries.value.map((e) => [e.asset.id, `${e.asset.name} ${e.asset.number}`.trim()]))
    errors.value = data.results.filter((r) => r.status === 'error').map((r) => `${names.get(r.asset) ?? r.asset}: ${r.error}`)
    toast.add({ severity: errors.value.length ? 'warn' : 'success', summary: `${data.recorded} Prüfungen erfasst`, life: 3000 })
    emit('done')
    if (!errors.value.length) emit('update:visible', false)
  } catch (error) {
    toast.add({ severity: 'error', summary: 'Nicht gespeichert', detail: getApiErrorMessage(error, 'Bitte erneut versuchen.'), life: 8000 })
  } finally {
    busy.value = false
  }
}

onMounted(load)
</script>

<style scoped>
.form { display: grid; gap: var(--jf-space-2); }
.meta { display: flex; flex-wrap: wrap; align-items: flex-end; gap: var(--jf-space-1-5); }
.field { display: grid; gap: 4px; font-size: var(--jf-text-sm); font-weight: var(--jf-weight-semibold); }
.check { display: inline-flex; align-items: center; gap: var(--jf-space-1); min-height: 2.5rem; font-size: var(--jf-text-sm); }
</style>

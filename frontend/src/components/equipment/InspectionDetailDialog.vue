<template>
  <AppDialog :visible="visible" :header="title" :style="{ width: 'min(40rem, 96vw)' }" :breakpoints="{ '640px': '100vw' }" @update:visible="emit('update:visible', $event)">
    <StateView v-if="state" :kind="state" @retry="load" />
    <div v-else-if="item" class="detail">
      <div class="head">
        <span class="result" :class="`result--${item.result}`">
          <i :class="item.result === 'passed' ? 'pi pi-check' : item.result === 'failed' ? 'pi pi-times' : 'pi pi-calendar'" aria-hidden="true"></i>
          {{ item.result === 'planned' ? 'Geplant' : item.result_display }}
        </span>
        <span class="muted">{{ item.asset.name }}</span>
      </div>
      <dl class="facts">
        <dt>Datum</dt><dd>{{ formatDay(item.date) }}</dd>
        <template v-if="item.code"><dt>Prüfart</dt><dd>{{ item.title || item.code }} <span class="mono">({{ item.code }})</span></dd></template>
        <template v-if="item.valid_until"><dt>Gültig bis</dt><dd>{{ formatDay(item.valid_until) }}</dd></template>
        <template v-if="item.performed_by"><dt>Geprüft von</dt><dd>{{ item.performed_by }}</dd></template>
        <template v-if="item.place"><dt>Prüfstelle</dt><dd>{{ item.place }}</dd></template>
      </dl>
      <p v-if="item.notes" class="notes">{{ item.notes }}</p>

      <section v-if="item.measurements?.length" aria-label="Messwerte" class="block">
        <h3>Messwerte</h3>
        <table class="values">
          <tbody>
            <tr v-for="m in item.measurements" :key="m.position" :class="{ bad: m.ok === false }">
              <th scope="row">{{ m.label }}</th>
              <td>{{ value(m) }}</td>
              <td class="muted">{{ range(m) }}</td>
              <td><i v-if="m.ok === false" class="pi pi-exclamation-triangle" aria-label="außerhalb des Solls"></i><i v-else-if="m.ok" class="pi pi-check" aria-label="in Ordnung"></i></td>
            </tr>
          </tbody>
        </table>
      </section>

      <section class="block" aria-label="Dokumente">
        <h3>Dokumente</h3>
        <button v-if="item.report" type="button" class="report" @click="openApiFile(`/equipment/reports/${item.report.id}/file/`, 'application/pdf', item.report.name)">
          <i class="pi pi-file-pdf" aria-hidden="true"></i> Prüfbericht: {{ item.report.name }}
        </button>
        <FileList
          :files="item.attachments"
          :base-path="`/equipment/inspections/${item.id}/attachments/`"
          :can-edit="item.may_attach"
          :busy="busy"
          :empty-text="item.report ? 'Keine weiteren Dokumente.' : 'Keine Dokumente – z. B. Prüfprotokoll oder Foto hier ablegen.'"
          @upload="upload"
          @remove="remove"
        />
      </section>
    </div>
  </AppDialog>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import AppDialog from '@/components/common/AppDialog.vue'
import { useToast } from 'primevue/usetoast'
import StateView, { stateForError, type StateKind } from '@/components/common/StateView.vue'
import FileList from '@/components/equipment/FileList.vue'
import { equipmentApi } from '@/api/equipment'
import type { FileRow, InspectionDetail, Measurement } from '@/types/equipment'
import { classifyApiError, getApiErrorMessage } from '@/utils/apiError'
import { formatDay } from '@/utils/equipmentDue'
import { openApiFile } from '@/utils/openFile'

const props = defineProps<{ visible: boolean; inspectionId: number }>()
const emit = defineEmits<{ 'update:visible': [value: boolean]; changed: [] }>()
const toast = useToast()
const item = ref<InspectionDetail | null>(null)
const state = ref<StateKind | null>('loading')
const busy = ref(false)
const title = computed(() => (item.value ? item.value.title || item.value.code || item.value.kind_display : 'Prüfung'))

async function load() {
  state.value = 'loading'
  try {
    item.value = (await equipmentApi.inspection(props.inspectionId)).data
    state.value = null
  } catch (error) {
    state.value = stateForError(classifyApiError(error))
  }
}
async function upload(files: File[]) {
  if (!item.value) return
  busy.value = true
  try {
    item.value.attachments = (await equipmentApi.uploadInspectionFiles(item.value.id, files)).data.attachments
    emit('changed')
    toast.add({ severity: 'success', summary: files.length === 1 ? 'Dokument abgelegt' : `${files.length} Dokumente abgelegt`, life: 2500 })
  } catch (error) {
    toast.add({ severity: 'error', summary: 'Nicht hochgeladen', detail: getApiErrorMessage(error, 'Format oder Größe prüfen.'), life: 8000 })
  } finally {
    busy.value = false
  }
}
async function remove(file: FileRow) {
  if (!item.value) return
  try {
    item.value.attachments = (await equipmentApi.removeInspectionFile(item.value.id, file.id)).data.attachments
    emit('changed')
  } catch (error) {
    toast.add({ severity: 'error', summary: 'Nicht entfernt', detail: getApiErrorMessage(error, 'Bitte erneut versuchen.'), life: 8000 })
  }
}
function value(m: Measurement) {
  if (m.value === null || m.value === '') return '–'
  if (m.kind === 'boolean') return m.value === true || m.value === 'true' ? 'ja' : 'nein'
  return `${String(m.value).replace('.', ',')}${m.unit ? ` ${m.unit}` : ''}`
}
function range(m: Measurement) {
  if (m.kind !== 'numeric' || (!m.min && !m.max)) return ''
  return `Soll ${[m.min, m.max].map((v) => (v ? String(v).replace('.', ',') : '…')).join(' – ')}`
}

onMounted(load)
</script>

<style scoped>
.detail { display: grid; gap: var(--jf-space-2); }
.head { display: flex; flex-wrap: wrap; align-items: center; gap: var(--jf-space-1-5); }
.result { display: inline-flex; align-items: center; gap: 6px; padding: 4px 12px; border-radius: 999px; font-weight: var(--jf-weight-bold); font-size: var(--jf-text-sm); }
.result--passed { background: var(--jf-color-success-surface); color: var(--jf-color-success); }
.result--failed { background: var(--jf-color-danger-surface); color: var(--jf-color-danger); }
.result--planned { background: var(--jf-color-info-surface); color: var(--jf-color-info); }
.muted { color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); }
.mono { font-family: ui-monospace, Consolas, monospace; color: var(--jf-color-text-muted); }
.facts { display: grid; grid-template-columns: max-content 1fr; gap: var(--jf-space-0-5) var(--jf-space-2); margin: 0; font-size: var(--jf-text-sm); }
.facts dt { color: var(--jf-color-text-muted); }
.facts dd { margin: 0; }
.notes { margin: 0; padding: var(--jf-space-1-5); border-radius: var(--jf-radius-md); background: var(--jf-color-ground); font-size: var(--jf-text-sm); white-space: pre-line; }
.block { display: grid; gap: var(--jf-space-1); }
.block h3 { margin: 0; font-size: var(--jf-text-md); }
.values { width: 100%; border-collapse: collapse; font-size: var(--jf-text-sm); }
.values th { text-align: left; font-weight: var(--jf-weight-medium); }
.values th, .values td { padding: var(--jf-space-0-5) var(--jf-space-1); border-bottom: 1px solid var(--jf-color-border); }
.values tr.bad { color: var(--jf-color-danger); }
.report { justify-self: start; display: inline-flex; align-items: center; gap: var(--jf-space-1); border: 0; background: none; padding: 0; color: var(--jf-color-primary); font: inherit; font-size: var(--jf-text-sm); text-decoration: underline; cursor: pointer; }
.report:focus-visible { outline: var(--jf-focus-ring); }
</style>

<template>
  <Dialog
    :visible="fileViewer.open"
    modal
    maximizable
    :header="header"
    class="file-viewer"
    :style="{ width: 'min(1100px, 96vw)' }"
    :breakpoints="{ '640px': '100vw' }"
    @update:visible="(v: boolean) => { if (!v) close() }"
  >
    <p v-if="fileViewer.loading" class="state" role="status"><i class="pi pi-spin pi-spinner" aria-hidden="true"></i> Datei wird geladen …</p>
    <Message v-else-if="fileViewer.error" severity="error" :closable="false">{{ fileViewer.error }}</Message>
    <div v-else-if="fileViewer.url" class="body" :class="{ 'body--versions': showVersions }">
      <div class="view">
        <PdfAnnotator v-if="editing && fileViewer.kind === 'pdf' && fileViewer.blob" :data="fileViewer.blob" :name="fileViewer.name" :can-replace="mayChange" class="frame" @replace="saveVersion" />
        <PdfPages v-else-if="fileViewer.kind === 'pdf' && fileViewer.blob" :data="fileViewer.blob" class="frame" />
        <img v-else-if="fileViewer.kind === 'image'" :src="fileViewer.url" :alt="fileViewer.name" class="image" />
        <p v-else class="state">Für diese Datei gibt es keine Vorschau. Bitte herunterladen.</p>
      </div>
      <aside v-if="showVersions" class="versions" aria-label="Versionen">
        <h3>Versionen</h3>
        <ol class="versions__list">
          <li v-for="row in versions" :key="row.number" class="version" :class="{ 'is-shown': shownNumber === row.number }">
            <button type="button" class="version__main" @click="openAttachmentVersion(row)">
              <strong>Version {{ row.number }}<span v-if="row.current" class="badge">aktuell</span></strong>
              <span class="muted">{{ formatDate(row.since) }}{{ row.by ? ` · ${row.by}` : '' }}</span>
              <span v-if="row.note" class="muted">{{ row.note }}</span>
            </button>
            <Button v-if="!row.current && mayChange && row.id" label="Wiederherstellen" icon="pi pi-replay" size="small" text :loading="busy" @click="restore(row)" />
          </li>
        </ol>
        <p class="muted small">Ersetzen oder Wiederherstellen legt immer eine neue Version an – frühere bleiben erhalten (in MPF als Revision).</p>
      </aside>
    </div>
    <template #footer>
      <Button v-if="fileViewer.attachmentId" :label="versions.length > 1 ? `Versionen (${versions.length})` : 'Versionen'" icon="pi pi-history" text severity="secondary" :aria-pressed="showVersions" @click="showVersions = !showVersions" />
      <Button v-if="canAnnotate" :label="editing ? 'Markieren beenden' : 'Markieren'" icon="pi pi-pencil" text severity="secondary" :aria-pressed="editing" @click="editing = !editing" />
      <span class="spacer"></span>
      <a v-if="fileViewer.url && fileViewer.kind !== 'other'" :href="fileViewer.url" target="_blank" rel="noopener" class="p-button p-button-text p-button-secondary link">
        <i class="pi pi-external-link" aria-hidden="true"></i> In neuem Tab öffnen
      </a>
      <a v-if="fileViewer.url" :href="fileViewer.url" :download="downloadName" class="p-button link">
        <i class="pi pi-download" aria-hidden="true"></i> Herunterladen
      </a>
    </template>
  </Dialog>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import Button from 'primevue/button'
import Dialog from 'primevue/dialog'
import Message from 'primevue/message'
import { useToast } from 'primevue/usetoast'
import PdfAnnotator from '@/components/common/PdfAnnotator.vue'
import PdfPages from '@/components/common/PdfPages.vue'
import { moduleEnabled } from '@/composables/useClientConfiguration'
import { getApiErrorMessage } from '@/utils/apiError'
import {
  attachmentVersions,
  closeFileViewer,
  fileViewer,
  openAttachmentVersion,
  openMediaFile,
  type AttachmentVersionRow,
} from '@/utils/openFile'

const toast = useToast()
const versions = ref<AttachmentVersionRow[]>([])
const mayChange = ref(false)
const showVersions = ref(false)
const editing = ref(false)
const busy = ref(false)

const shownNumber = computed(() => fileViewer.versionNumber ?? versions.value.find((v) => v.current)?.number ?? null)
const header = computed(() => (fileViewer.versionNumber ? `${fileViewer.name} · Version ${fileViewer.versionNumber}` : fileViewer.name))
// Markieren nur mit Admin-Schalter UND Recht am Dokument, und nur an der aktuellen Fassung
const canAnnotate = computed(
  () => moduleEnabled('pdf_annotations') && mayChange.value && fileViewer.kind === 'pdf' && !!fileViewer.attachmentId && !fileViewer.versionNumber
)
const downloadName = computed(() => {
  const name = fileViewer.name || 'Dokument'
  if (/\.[a-z0-9]{2,5}$/i.test(name)) return name
  return fileViewer.kind === 'pdf' ? `${name}.pdf` : name
})

function formatDate(value: string | null) {
  return value ? new Date(value).toLocaleString('de-DE', { dateStyle: 'medium', timeStyle: 'short' }) : ''
}

async function loadVersions() {
  if (!fileViewer.attachmentId) {
    versions.value = []
    mayChange.value = false
    return
  }
  try {
    const { data } = await attachmentVersions.list(fileViewer.attachmentId)
    versions.value = data.versions
    mayChange.value = data.may_change
  } catch {
    versions.value = []
    mayChange.value = false
  }
}
let loadedFor: number | null = null
watch(() => [fileViewer.open, fileViewer.attachmentId] as const, ([open, id]) => {
  if (!open) {
    showVersions.value = false
    editing.value = false
    loadedFor = null
    return
  }
  if (id !== loadedFor) {
    loadedFor = id
    void loadVersions()
  }
}, { immediate: true })
watch(() => fileViewer.versionNumber, (n) => { if (n) editing.value = false })

function close() {
  closeFileViewer()
}

/** Nach dem Speichern: neue aktuelle Fassung (frische Adresse aus der Antwort) und Versionsliste neu laden. */
async function reopen(data: { id: number; name: string; file_url?: string | null }) {
  editing.value = false
  if (data.file_url) await openMediaFile(data.file_url, data.name, data.id)
  await loadVersions()
  showVersions.value = true
}

async function saveVersion(file: Blob) {
  const id = fileViewer.attachmentId
  if (!id) return
  busy.value = true
  try {
    const name = /\.pdf$/i.test(fileViewer.name) ? fileViewer.name : `${fileViewer.name}.pdf`
    const { data } = await attachmentVersions.replace(id, file, name, 'Markierungen')
    toast.add({ severity: 'success', summary: 'Als neue Version gespeichert', detail: 'Die vorherige Fassung bleibt unter „Versionen“ erhalten.', life: 4000 })
    await reopen(data as { id: number; name: string; file_url?: string | null })
  } catch (error) {
    toast.add({ severity: 'error', summary: 'Nicht gespeichert', detail: getApiErrorMessage(error, 'Bitte erneut versuchen.'), life: 5000 })
  } finally {
    busy.value = false
  }
}

async function restore(row: AttachmentVersionRow) {
  const id = fileViewer.attachmentId
  if (!id || !row.id) return
  busy.value = true
  try {
    const { data } = await attachmentVersions.restore(id, row.id)
    toast.add({ severity: 'success', summary: `Version ${row.number} wiederhergestellt`, detail: 'Sie ist jetzt die aktuelle Fassung.', life: 4000 })
    await reopen(data as { id: number; name: string; file_url?: string | null })
  } catch (error) {
    toast.add({ severity: 'error', summary: 'Nicht wiederhergestellt', detail: getApiErrorMessage(error, 'Bitte erneut versuchen.'), life: 5000 })
  } finally {
    busy.value = false
  }
}
</script>

<style scoped>
.body { display: grid; grid-template-columns: minmax(0, 1fr); gap: var(--jf-space-1-5); }
.body--versions { grid-template-columns: minmax(0, 1fr); }
@media (min-width: 900px) { .body--versions { grid-template-columns: minmax(0, 1fr) 17rem; } }
.view { min-width: 0; }
.frame { width: 100%; height: 75vh; }
.image { display: block; max-width: 100%; max-height: 75vh; margin: 0 auto; }
.state { display: flex; align-items: center; gap: var(--jf-space-1); color: var(--jf-color-text-muted); }
.link { display: inline-flex; align-items: center; gap: var(--jf-space-1); text-decoration: none; }
.spacer { flex: 1; }
.versions { display: grid; align-content: start; gap: var(--jf-space-1); min-width: 0; }
.versions h3 { margin: 0; font-size: var(--jf-text-base); }
.versions__list { list-style: none; margin: 0; padding: 0; display: grid; gap: var(--jf-space-0-5); }
.version { display: grid; gap: 2px; padding: var(--jf-space-1); border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-md); }
.version.is-shown { border-color: var(--jf-color-primary); background: var(--jf-color-selected); }
.version__main { display: grid; gap: 2px; padding: 0; border: 0; background: none; color: var(--jf-color-text); font: inherit; text-align: left; cursor: pointer; }
.version__main:focus-visible { outline: var(--jf-focus-ring); outline-offset: 2px; }
.badge { margin-left: var(--jf-space-1); padding: 0 6px; border-radius: 999px; background: var(--jf-color-primary); color: var(--jf-color-on-primary); font-size: var(--jf-text-xs); font-weight: var(--jf-weight-semibold); }
.muted { color: var(--jf-color-text-muted); font-size: var(--jf-text-xs); }
.small { margin: 0; }
:global(.file-viewer .p-dialog-footer) { display: flex; flex-wrap: wrap; align-items: center; gap: var(--jf-space-1); }
:global(.file-viewer.p-dialog-maximized .frame) { height: calc(100vh - 10rem); }
</style>

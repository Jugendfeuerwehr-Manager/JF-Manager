<template>
  <AppDialog
    :visible="fileViewer.open"
    maximizable
    :header="fileViewer.name"
    class="file-viewer"
    :style="{ width: 'min(1100px, 96vw)' }"
    @update:visible="(v: boolean) => { if (!v) closeFileViewer() }"
  >
    <p v-if="fileViewer.loading" class="state" role="status"><i class="pi pi-spin pi-spinner" aria-hidden="true"></i> Datei wird geladen …</p>
    <Message v-else-if="fileViewer.error" severity="error" :closable="false">{{ fileViewer.error }}</Message>
    <template v-else-if="fileViewer.url">
      <PdfPages v-if="fileViewer.kind === 'pdf' && fileViewer.blob" :data="fileViewer.blob" class="frame" />
      <img v-else-if="fileViewer.kind === 'image'" :src="fileViewer.url" :alt="fileViewer.name" class="image" />
      <p v-else class="state">Für diese Datei gibt es keine Vorschau. Bitte herunterladen.</p>
    </template>
    <template #footer>
      <a v-if="fileViewer.url && fileViewer.kind !== 'other'" :href="fileViewer.url" target="_blank" rel="noopener" class="p-button p-button-text p-button-secondary link">
        <i class="pi pi-external-link" aria-hidden="true"></i> In neuem Tab öffnen
      </a>
      <a v-if="fileViewer.url" :href="fileViewer.url" :download="downloadName" class="p-button link">
        <i class="pi pi-download" aria-hidden="true"></i> Herunterladen
      </a>
    </template>
  </AppDialog>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import AppDialog from '@/components/common/AppDialog.vue'
import Message from 'primevue/message'
import PdfPages from '@/components/common/PdfPages.vue'
import { closeFileViewer, fileViewer } from '@/utils/openFile'

const downloadName = computed(() => {
  const name = fileViewer.name || 'Dokument'
  if (/\.[a-z0-9]{2,5}$/i.test(name)) return name
  return fileViewer.kind === 'pdf' ? `${name}.pdf` : name
})
</script>

<style scoped>
.frame { width: 100%; height: 75vh; }
.image { display: block; max-width: 100%; max-height: 75vh; margin: 0 auto; }
.state { display: flex; align-items: center; gap: var(--jf-space-1); color: var(--jf-color-text-muted); }
.link { display: inline-flex; align-items: center; gap: var(--jf-space-1); text-decoration: none; }
:global(.file-viewer.p-dialog-maximized .frame) { height: calc(100vh - 10rem); }
:global(.file-viewer.app-dialog--page .frame) { height: 100%; }
</style>

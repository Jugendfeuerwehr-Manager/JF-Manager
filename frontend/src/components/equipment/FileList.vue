<template>
  <div class="files">
    <p v-if="!files.length" class="muted">{{ emptyText }}</p>
    <ul v-else class="files__list">
      <li v-for="file in files" :key="file.id" class="file">
        <i :class="file.mime === 'application/pdf' ? 'pi pi-file-pdf' : file.mime.startsWith('image/') ? 'pi pi-image' : 'pi pi-file'" aria-hidden="true"></i>
        <button type="button" class="file__name" @click="open(file)">{{ file.name }}</button>
        <span class="muted">{{ formatSize(file.size) }}<template v-if="file.version && file.version > 1"> · Version {{ file.version }}</template><template v-if="file.from_mpf"> · aus MPF</template></span>
        <Button v-if="canEdit" icon="pi pi-times" text rounded size="small" severity="secondary" :aria-label="`${file.name} entfernen`" @click="emit('remove', file)" />
      </li>
    </ul>
    <label v-if="canEdit" class="drop" :class="{ 'drop--over': over }" @dragover.prevent="over = true" @dragleave="over = false" @drop.prevent="onDrop">
      <i class="pi pi-upload" aria-hidden="true"></i>
      <span>{{ busy ? 'Wird hochgeladen …' : 'Dateien hierher ziehen oder auswählen' }}</span>
      <input type="file" multiple class="sr-only" accept=".pdf,.jpg,.jpeg,.png,.gif,.webp,.doc,.docx,.xls,.xlsx,.txt,.csv" @change="onPick" />
    </label>
  </div>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import Button from 'primevue/button'
import type { FileRow } from '@/types/equipment'
import { openApiFile } from '@/utils/openFile'

const props = withDefaults(defineProps<{ files: FileRow[]; basePath: string; canEdit?: boolean; busy?: boolean; emptyText?: string }>(), {
  canEdit: false,
  busy: false,
  emptyText: 'Keine Dokumente.',
})
const emit = defineEmits<{ upload: [files: File[]]; remove: [file: FileRow] }>()
const over = ref(false)

function open(file: FileRow) {
  // Mit Anhangs-ID: die Vorschau bietet Versionen, Ersetzen/Wiederherstellen und (falls aktiv) Markieren.
  void openApiFile(`${props.basePath}${file.id}/`, file.mime, file.name, file.id)
}
function onPick(event: Event) {
  const input = event.target as HTMLInputElement
  const picked = Array.from(input.files ?? [])
  if (picked.length) emit('upload', picked)
  input.value = ''
}
function onDrop(event: DragEvent) {
  over.value = false
  const dropped = Array.from(event.dataTransfer?.files ?? [])
  if (dropped.length) emit('upload', dropped)
}
function formatSize(size: number | null) {
  if (!size) return ''
  return size > 1024 * 1024 ? `${(size / 1024 / 1024).toFixed(1).replace('.', ',')} MB` : `${Math.max(1, Math.round(size / 1024))} KB`
}
</script>

<style scoped>
.files { display: grid; gap: var(--jf-space-1); }
.files__list { list-style: none; margin: 0; padding: 0; display: grid; gap: 2px; }
.file { display: flex; align-items: center; gap: var(--jf-space-1); min-height: 2.5rem; border-bottom: 1px solid var(--jf-color-border); font-size: var(--jf-text-sm); }
.file i { color: var(--jf-color-primary); }
.file__name { flex: 1; min-width: 0; border: 0; background: none; padding: 0; color: var(--jf-color-primary); font: inherit; text-align: left; text-decoration: underline; cursor: pointer; overflow-wrap: anywhere; }
.file__name:focus-visible { outline: var(--jf-focus-ring); }
.muted { margin: 0; color: var(--jf-color-text-muted); font-size: var(--jf-text-xs); }
.drop { display: flex; align-items: center; justify-content: center; gap: var(--jf-space-1); min-height: 3rem; padding: var(--jf-space-1); border: 2px dashed var(--jf-color-border); border-radius: var(--jf-radius-md); font-size: var(--jf-text-sm); color: var(--jf-color-text-muted); cursor: pointer; }
.drop:focus-within { outline: var(--jf-focus-ring); outline-offset: 2px; }
.drop--over { border-color: var(--jf-color-primary); background: var(--jf-color-selected); }
.sr-only { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); }
</style>

<template>
  <div class="annot">
    <div class="annot__bar" role="toolbar" aria-label="Markieren">
      <button v-for="tool in tools" :key="tool.key" type="button" class="annot__tool" :class="{ 'is-on': mode === tool.key }" :aria-pressed="mode === tool.key" @click="setMode(tool.key)">
        <i :class="tool.icon" aria-hidden="true"></i> {{ tool.label }}
      </button>
      <span class="annot__spacer"></span>
      <Button label="Kopie herunterladen" icon="pi pi-download" size="small" severity="secondary" outlined :loading="busy === 'download'" :disabled="!ready" @click="download" />
      <Button v-if="canReplace" label="Als neue Version speichern" icon="pi pi-save" size="small" :loading="busy === 'replace'" :disabled="!ready" @click="saveAsVersion" />
    </div>
    <p v-if="error" class="annot__state" role="alert">{{ error }}</p>
    <div ref="container" class="annot__container">
      <div class="pdfViewer"></div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref } from 'vue'
import Button from 'primevue/button'
import { AnnotationEditorType, getDocument, GlobalWorkerOptions, type PDFDocumentLoadingTask, type PDFDocumentProxy } from 'pdfjs-dist'
import { EventBus, PDFViewer } from 'pdfjs-dist/web/pdf_viewer.mjs'
import 'pdfjs-dist/web/pdf_viewer.css'
import workerUrl from 'pdfjs-dist/build/pdf.worker.min.mjs?url'
import { readBytes } from '@/utils/openFile'

/**
 * PDF markieren (Stift, Text, Hervorheben) mit dem Editor von pdf.js. Gespeichert wird nie still: entweder als
 * bearbeitete Kopie zum Herunterladen oder – mit Recht am Dokument – als neue Version (die alte bleibt erhalten).
 */
GlobalWorkerOptions.workerSrc = workerUrl

const props = defineProps<{ data: Blob; name: string; canReplace: boolean }>()
const emit = defineEmits<{ replace: [file: Blob] }>()

type Tool = 'none' | 'ink' | 'freetext' | 'highlight'
const tools: { key: Tool; label: string; icon: string }[] = [
  { key: 'none', label: 'Ansehen', icon: 'pi pi-eye' },
  { key: 'ink', label: 'Stift', icon: 'pi pi-pencil' },
  { key: 'highlight', label: 'Hervorheben', icon: 'pi pi-bookmark' },
  { key: 'freetext', label: 'Text', icon: 'pi pi-align-left' },
]
const MODES: Record<Tool, number> = {
  none: AnnotationEditorType.NONE,
  ink: AnnotationEditorType.INK,
  freetext: AnnotationEditorType.FREETEXT,
  highlight: AnnotationEditorType.HIGHLIGHT,
}

const container = ref<HTMLDivElement | null>(null)
const mode = ref<Tool>('none')
const ready = ref(false)
const busy = ref<'' | 'download' | 'replace'>('')
const error = ref('')
let task: PDFDocumentLoadingTask | null = null
let doc: PDFDocumentProxy | null = null
let viewer: PDFViewer | null = null

function setMode(tool: Tool) {
  mode.value = tool
  if (viewer) viewer.annotationEditorMode = { mode: MODES[tool] }
}

async function bytes(): Promise<Blob> {
  const data = await doc!.saveDocument()
  return new Blob([data], { type: 'application/pdf' })
}

async function download() {
  busy.value = 'download'
  try {
    const url = URL.createObjectURL(await bytes())
    const link = document.createElement('a')
    link.href = url
    link.download = /\.pdf$/i.test(props.name) ? props.name.replace(/\.pdf$/i, ' (bearbeitet).pdf') : `${props.name} (bearbeitet).pdf`
    link.click()
    setTimeout(() => URL.revokeObjectURL(url), 1000)
  } finally {
    busy.value = ''
  }
}

async function saveAsVersion() {
  busy.value = 'replace'
  try {
    emit('replace', await bytes())
  } finally {
    busy.value = ''
  }
}

onMounted(async () => {
  try {
    const eventBus = new EventBus()
    viewer = new PDFViewer({ container: container.value!, eventBus, annotationEditorMode: AnnotationEditorType.NONE })
    eventBus.on('pagesinit', () => {
      if (viewer) viewer.currentScaleValue = 'page-width'
      ready.value = true
    })
    task = getDocument({ data: new Uint8Array(await readBytes(props.data)) }) // Bytes statt blob:-Adresse, s. PdfPages (CSP)
    doc = await task.promise
    viewer.setDocument(doc)
  } catch {
    error.value = 'Das PDF lässt sich hier nicht bearbeiten.'
  }
})
onBeforeUnmount(() => {
  viewer?.cleanup()
  void task?.destroy()
})
</script>

<style scoped>
.annot { display: grid; grid-template-rows: auto auto 1fr; height: 100%; min-height: 0; }
.annot__bar { display: flex; flex-wrap: wrap; align-items: center; gap: var(--jf-space-0-5); padding-bottom: var(--jf-space-1); }
.annot__spacer { flex: 1; }
.annot__tool { display: inline-flex; align-items: center; gap: 6px; min-height: 2.25rem; padding: 0 var(--jf-space-1); border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-md); background: var(--jf-color-card); color: var(--jf-color-text); font: inherit; font-size: var(--jf-text-sm); cursor: pointer; }
.annot__tool.is-on { border-color: var(--jf-color-primary); background: var(--jf-color-selected); color: var(--jf-color-primary); font-weight: var(--jf-weight-semibold); }
.annot__tool:focus-visible { outline: var(--jf-focus-ring); outline-offset: 2px; }
.annot__state { color: var(--jf-color-danger); }
/* PDFViewer verlangt einen absolut positionierten Scroll-Container */
.annot__container { position: absolute; inset: 0; overflow: auto; background: var(--jf-color-ground); border-radius: var(--jf-radius-md); }
.annot { position: relative; }
.annot > .annot__container { position: absolute; top: 3.25rem; }
</style>

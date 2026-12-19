<template>
  <div class="pdf">
    <div class="pdf__bar" role="toolbar" aria-label="PDF-Ansicht">
      <span class="pdf__pages">{{ pageCount ? `${pageCount} ${pageCount === 1 ? 'Seite' : 'Seiten'}` : '' }}</span>
      <Button icon="pi pi-search-minus" text rounded size="small" severity="secondary" aria-label="Verkleinern" :disabled="zoom <= 0.5" @click="setZoom(zoom - 0.25)" />
      <button type="button" class="pdf__zoom" aria-label="Auf Breite einpassen" @click="setZoom(1)">{{ Math.round(zoom * 100) }} %</button>
      <Button icon="pi pi-search-plus" text rounded size="small" severity="secondary" aria-label="Vergrößern" :disabled="zoom >= 3" @click="setZoom(zoom + 0.25)" />
    </div>
    <p v-if="error" class="pdf__state" role="alert">{{ error }}</p>
    <p v-else-if="!pageCount" class="pdf__state" role="status"><i class="pi pi-spin pi-spinner" aria-hidden="true"></i> PDF wird geöffnet …</p>
    <div ref="scroller" class="pdf__scroll">
      <div
        v-for="page in pageCount"
        :key="page"
        :ref="(el) => registerPage(page, el as HTMLElement | null)"
        class="pdf__page"
        :style="{ aspectRatio: ratios[page - 1] ?? 0.7071 }"
        :data-page="page"
        :aria-label="`Seite ${page}`"
        role="img"
      >
        <canvas></canvas>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import Button from 'primevue/button'
import { getDocument, GlobalWorkerOptions, type PDFDocumentLoadingTask, type PDFDocumentProxy } from 'pdfjs-dist'
import workerUrl from 'pdfjs-dist/build/pdf.worker.min.mjs?url'
import { readBytes } from '@/utils/openFile'

/**
 * Seiten eines PDFs in der App zeichnen (pdf.js) – unabhängig vom PDF-Viewer des Browsers, auch auf dem Handy.
 * Seiten werden erst gezeichnet, wenn sie in Sicht kommen; Zoom 100 % = Breite des Fensters.
 *
 * pdf.js bekommt die Bytes, keine Adresse: Mit einer blob:-Adresse lädt pdf.js per fetch, und das verbietet die
 * Content-Security-Policy der Installation (connect-src 'self'). In Produktion blieb die Vorschau deshalb leer (#75).
 */
GlobalWorkerOptions.workerSrc = workerUrl

const props = defineProps<{ data: Blob }>()
const scroller = ref<HTMLElement | null>(null)
const pageCount = ref(0)
const ratios = ref<number[]>([])
const zoom = ref(1)
const error = ref('')
const elements = new Map<number, HTMLElement>()
const rendered = new Map<number, number>() // Seite → gezeichnete Breite
let doc: PDFDocumentProxy | null = null
let task: PDFDocumentLoadingTask | null = null
let observer: IntersectionObserver | null = null
let opening = 0

function registerPage(page: number, el: HTMLElement | null) {
  if (!el) return
  elements.set(page, el)
  observer?.observe(el)
}

async function renderPage(page: number) {
  const el = elements.get(page)
  if (!doc || !el) return
  const width = Math.round(el.clientWidth * (window.devicePixelRatio || 1))
  if (!width || rendered.get(page) === width) return
  rendered.set(page, width)
  const pdfPage = await doc.getPage(page)
  const base = pdfPage.getViewport({ scale: 1 })
  const viewport = pdfPage.getViewport({ scale: width / base.width })
  const canvas = el.querySelector('canvas')!
  canvas.width = Math.round(viewport.width)
  canvas.height = Math.round(viewport.height)
  await pdfPage.render({ canvas, viewport }).promise
}

function setZoom(value: number) {
  zoom.value = Math.min(3, Math.max(0.5, value))
}

async function open(data: Blob) {
  const current = ++opening
  error.value = ''
  pageCount.value = 0
  rendered.clear()
  try {
    await task?.destroy()
    const bytes = new Uint8Array(await readBytes(data))
    if (current !== opening) return
    task = getDocument({ data: bytes })
    doc = await task.promise
    const sizes = await Promise.all(
      Array.from({ length: doc.numPages }, async (_, i) => {
        const vp = (await doc!.getPage(i + 1)).getViewport({ scale: 1 })
        return vp.width / vp.height
      })
    )
    ratios.value = sizes
    pageCount.value = doc.numPages
  } catch {
    error.value = 'Das PDF lässt sich nicht anzeigen. Bitte herunterladen.'
  }
}

onMounted(() => {
  observer = new IntersectionObserver(
    (entries) => entries.filter((e) => e.isIntersecting).forEach((e) => void renderPage(Number((e.target as HTMLElement).dataset.page))),
    { root: scroller.value, rootMargin: '600px 0px' }
  )
  for (const el of elements.values()) observer.observe(el)
  void open(props.data)
})
watch(() => props.data, (data) => void open(data))
watch(zoom, async () => {
  if (scroller.value) scroller.value.style.setProperty('--pdf-zoom', String(zoom.value))
  rendered.clear()
  await nextTick()
  for (const [page, el] of elements) {
    const box = el.getBoundingClientRect()
    const view = scroller.value?.getBoundingClientRect()
    if (view && box.bottom > view.top - 600 && box.top < view.bottom + 600) void renderPage(page)
  }
})
onBeforeUnmount(() => {
  observer?.disconnect()
  void task?.destroy()
})
</script>

<style scoped>
.pdf { display: grid; grid-template-rows: auto auto 1fr; height: 100%; min-height: 0; }
.pdf__bar { display: flex; align-items: center; gap: var(--jf-space-0-5); padding-bottom: var(--jf-space-1); }
.pdf__pages { flex: 1; font-size: var(--jf-text-sm); color: var(--jf-color-text-muted); }
.pdf__zoom { min-width: 4rem; min-height: 2rem; border: 0; background: none; color: var(--jf-color-text); font: inherit; font-size: var(--jf-text-sm); cursor: pointer; border-radius: var(--jf-radius-md); }
.pdf__zoom:hover { background: var(--surface-hover); }
.pdf__zoom:focus-visible { outline: var(--jf-focus-ring); }
.pdf__state { display: flex; align-items: center; gap: var(--jf-space-1); color: var(--jf-color-text-muted); }
.pdf__scroll { --pdf-zoom: 1; overflow: auto; min-height: 0; padding: var(--jf-space-1); border-radius: var(--jf-radius-md); background: var(--jf-color-ground); }
.pdf__page { width: calc(100% * var(--pdf-zoom)); margin: 0 auto var(--jf-space-1); border: 1px solid var(--jf-color-border); }
.pdf__page canvas { display: block; width: 100%; height: 100%; }
</style>

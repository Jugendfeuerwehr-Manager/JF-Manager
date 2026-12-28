<template>
  <AppDialog visible header="PDF erstellen" :style="{ width: '40rem' }" @update:visible="emit('close')">
    <div class="content">
      <p class="note">Mit Namen, Logo und Farbe eurer Organisation. Hinweise wie „Geringe Teilnahme“ stehen nicht darin.</p>
      <fieldset>
        <legend>Inhalt</legend>
        <label v-for="option in OPTIONS" :key="option.value">
          <input v-model="sections" type="checkbox" :value="option.value">
          <span>{{ option.label }}<small>{{ option.hint }}</small></span>
        </label>
      </fieldset>

      <p v-if="!sections.length" class="note">Wähle mindestens einen Inhalt.</p>
      <p v-else-if="error" role="alert" class="error"><i class="pi pi-exclamation-triangle" aria-hidden="true"></i> {{ error }}</p>
      <p v-else-if="creating && !blob" role="status" class="note"><i class="pi pi-spin pi-spinner" aria-hidden="true"></i> Vorschau wird erstellt …</p>
      <div v-if="blob && sections.length" class="preview" :aria-busy="creating || undefined"><PdfPages :data="blob" /></div>
    </div>
    <template #footer>
      <Button label="Abbrechen" severity="secondary" outlined @click="emit('close')" />
      <Button label="Herunterladen" icon="pi pi-download" :loading="creating" :disabled="!blob || !sections.length" @click="download" />
    </template>
  </AppDialog>
</template>

<script setup lang="ts">
import { defineAsyncComponent, onBeforeUnmount, ref, shallowRef, watch } from 'vue'
import Button from 'primevue/button'
import AppDialog from '@/components/common/AppDialog.vue'
import { useAttendanceReportPdf } from '@/composables/useAttendanceReportPdf'
import type { ReportPeople } from '@/utils/attendanceReport'
import type { ReportPdfSection } from '@/utils/attendanceReportPdf'
import { downloadBlob } from '@/utils/downloadBlob'

const PdfPages = defineAsyncComponent(() => import('@/components/common/PdfPages.vue'))

const props = defineProps<{ people: ReportPeople }>()
const emit = defineEmits<{ close: [] }>()
const { createPdf, pdfFilename } = useAttendanceReportPdf()

const OPTIONS: { value: ReportPdfSection; label: string; hint: string }[] = [
  { value: 'overview', label: 'Übersicht', hint: 'Kennzahlen, Monatsverlauf, Orte und Gruppen' },
  { value: 'people', label: 'Personen', hint: 'Quote, Stunden und Vorjahr je Person' },
  { value: 'matrix', label: 'Wer war wann da', hint: 'Raster im Querformat, bei vielen Personen auf mehreren Blättern' },
  { value: 'services', label: 'Dienste', hint: 'Datum, Thema, Ort und Teilnahme' },
  { value: 'records', label: 'Einzelnachweise', hint: 'Ein Blatt je Person mit Unterschriftenzeile' },
]

const sections = ref<ReportPdfSection[]>(['overview', 'people', 'matrix', 'services'])
const blob = shallowRef<Blob | null>(null)
const creating = ref(false)
const error = ref('')
let requestId = 0
let timer: ReturnType<typeof setTimeout> | undefined

async function create() {
  const id = ++requestId
  error.value = ''
  try {
    const result = await createPdf({ people: props.people, sections: sections.value })
    if (id === requestId) blob.value = result
  } catch {
    if (id !== requestId) return
    blob.value = null
    error.value = 'Das PDF konnte nicht erstellt werden. Bitte erneut versuchen.'
  } finally {
    if (id === requestId) creating.value = false
  }
}

// The file offered for download is the one in the preview; several quick choices build it once.
watch(sections, (chosen) => {
  clearTimeout(timer)
  requestId += 1
  creating.value = chosen.length > 0
  if (chosen.length) timer = setTimeout(create, 250)
}, { immediate: true })
onBeforeUnmount(() => {
  clearTimeout(timer)
  requestId += 1
})

function download() {
  if (blob.value) downloadBlob(blob.value, pdfFilename())
}
</script>

<style scoped>
.content { display: flex; flex-direction: column; gap: var(--jf-space-1-5); }
fieldset { margin: 0; padding: 0; border: 0; }
legend { padding: 0; font-weight: var(--jf-weight-semibold); }
label { display: flex; align-items: center; gap: var(--jf-space-1); min-height: var(--jf-touch-target); padding: var(--jf-space-0-5) 0; border-bottom: 1px solid var(--jf-color-border); cursor: pointer; }
input { flex: none; width: 1.25rem; height: 1.25rem; margin: 0; accent-color: var(--jf-color-primary); }
small { display: block; font-size: var(--jf-text-sm); color: var(--jf-color-text-muted); }
.preview { height: 46dvh; }
.preview[aria-busy] { opacity: 0.5; }
.note { margin: 0; font-size: var(--jf-text-sm); color: var(--jf-color-text-muted); }
.error { margin: 0; color: var(--jf-color-danger); }
</style>

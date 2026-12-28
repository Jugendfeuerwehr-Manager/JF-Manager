<template>
  <div class="handout-page">
    <div class="handout-toolbar">
      <Button icon="pi pi-arrow-left" text @click="$router.back()" label="Zurück" />
      <div class="spacer" />
      <Button icon="pi pi-print" label="Drucken" outlined size="small" @click="printPage" />
      <Button icon="pi pi-file-pdf" label="PDF herunterladen" size="small" :loading="generatingPdf" @click="downloadPdf" />
    </div>

    <p v-if="pdfError" role="alert">{{ pdfError }}</p>
    <div v-if="loading" class="loading-state">
      <ProgressSpinner />
    </div>

    <div v-else-if="handout" id="handout-print-area">
      <TrainingHandout :handout="handout" :org-name="branding?.title ?? ''" :logo-url="branding?.logo_url ?? ''" />
    </div>

    <div v-else class="error-state">
      <p>Handout konnte nicht geladen werden.</p>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { useRoute } from 'vue-router'
import Button from 'primevue/button'
import ProgressSpinner from 'primevue/progressspinner'
import TrainingHandout from '@/components/training/organisms/TrainingHandout.vue'
import { brandingApi } from '@/api/branding'
import { buildHandoutPdf } from '@/components/training/utils/handoutPdf'
import { htmlToPdfContent } from '@/components/training/utils/handoutPdfHtml'
import { useTrainingStore } from '@/stores/training'
import { downloadPdfDocument, loadPdfImage, loadPdfTheme } from '@/utils/pdfTheme'
import type { PublicBranding } from '@/types/settings'

const route = useRoute()
const trainingStore = useTrainingStore()
const generatingPdf = ref(false)
const pdfError = ref('')
const sessionId = computed(() => Number(route.params.id))
const handout = computed(() => trainingStore.handout)
const loading = computed(() => trainingStore.loading)

const branding = ref<PublicBranding | null>(null)

onMounted(() => {
  void trainingStore.fetchHandout(sessionId.value)
  void brandingApi.getPublicBranding().then((r) => { branding.value = r.data }).catch(() => undefined)
})

function printPage() {
  window.print()
}

async function downloadPdf() {
  if (!handout.value) return
  generatingPdf.value = true
  pdfError.value = ''
  try {
    const docDef = await buildHandoutPdf(handout.value, {
      theme: await loadPdfTheme(branding.value),
      renderHtml: (html) => htmlToPdfContent(html, loadPdfImage),
    })
    await downloadPdfDocument(docDef, `handout-${sessionId.value}.pdf`)
  } catch {
    pdfError.value = 'PDF konnte nicht erstellt werden. Bitte erneut versuchen.'
  } finally {
    generatingPdf.value = false
  }
}
</script>

<style scoped>
.handout-page { display: flex; flex-direction: column; min-height: 100vh; }
/* Auto margins disable stretching in the flex column; without a width the
   area grew to its content and widened the page on phones. */
#handout-print-area { width: 100%; min-width: 0; box-sizing: border-box; }

.handout-toolbar {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  padding: 0.75rem 1.5rem;
  border-bottom: 1px solid var(--surface-border);
  background: var(--surface-card);
  flex-shrink: 0;
}
.spacer { flex: 1; }

#handout-print-area { padding: 1.5rem; max-width: 960px; margin: 0 auto; }

.loading-state, .error-state {
  display: flex;
  justify-content: center;
  padding: 3rem;
}

@media print {
  .handout-toolbar { display: none; }
  #handout-print-area { padding: 0; max-width: 100%; }
  .handout-page { min-height: auto; }
}
</style>

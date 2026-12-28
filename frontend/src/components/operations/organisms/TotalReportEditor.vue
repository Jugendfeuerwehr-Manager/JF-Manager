<template>
  <div class="editor">
    <section class="card" aria-labelledby="op-kind">
      <h2 id="op-kind">Einsatzart</h2>
      <ChoiceChips v-if="report.kinds.length" label="Einsatzart" :options="report.kinds" :model-value="report.current_kind || null" :disabled="!editable" @update:model-value="setKind" />
      <p v-if="report.kinds.length" class="muted">Vom Stichwort vorgeschlagen. Ein Wechsel tauscht Fragen und Textbausteine, gegebene Antworten bleiben gespeichert.</p>
      <p v-else class="muted">Es gibt noch keine eigenen Berichtsvorlagen, deshalb erscheinen nur allgemeine Fragen.</p>
    </section>
    <section class="card" aria-labelledby="op-questions">
      <h2 id="op-questions">Fragen zu {{ report.template_name }}</h2>
      <ReportQuestions :schema="report.schema" :answers="report.answers" :disabled="!editable" @change="store.saveReport({ answers: $event })" />
    </section>
    <section class="card" aria-labelledby="op-text">
      <div class="row row--between">
        <h2 id="op-text">Bericht</h2>
        <div v-if="editable" class="row">
          <Button v-if="previous !== null" label="Rückgängig" icon="pi pi-undo" text @click="undo" />
          <Button :label="text.trim() ? 'Aus Antworten neu aufbauen' : 'Aus Antworten vorschlagen'" severity="secondary" outlined @click="rebuild" />
        </div>
      </div>
      <Textarea v-model="text" rows="12" auto-resize maxlength="50000" aria-labelledby="op-text" :disabled="!editable" @blur="saveText" />
      <p class="muted" role="status">{{ text === report.text ? (text ? 'Gespeichert' : 'Noch kein Text') : 'Wird gespeichert, sobald du das Feld verlässt' }}</p>
    </section>
  </div>
</template>

<script setup lang="ts">
import { ref, watch } from 'vue'
import Button from 'primevue/button'
import Textarea from 'primevue/textarea'
import ChoiceChips from '@/components/operations/atoms/ChoiceChips.vue'
import ReportQuestions from '@/components/operations/molecules/ReportQuestions.vue'
import { useOperationsStore } from '@/stores/operations'
import type { TotalReport } from '@/types/operations'

const props = defineProps<{ report: TotalReport; editable: boolean }>()
const store = useOperationsStore()
const text = ref(props.report.text)
const previous = ref<string | null>(null)
// Answers are saved in between; text that is still being written must survive that.
watch(() => props.report.text, (saved, before) => { if (text.value === before) text.value = saved })

function setKind(kind: string | string[] | null) {
  if (typeof kind === 'string') void store.saveReport({ kind })
}
async function saveText() {
  if (text.value !== props.report.text) await store.saveReport({ text: text.value })
}
async function rebuild() {
  previous.value = text.value.trim() ? text.value : null
  text.value = props.report.suggestion
  await saveText()
}
async function undo() {
  text.value = previous.value ?? ''
  previous.value = null
  await saveText()
}
async function append(block: string) {
  text.value = [text.value.trimEnd(), block].filter(Boolean).join('\n\n')
  await saveText()
}
defineExpose({ append, saveText })
</script>

<style scoped src="./operationCards.css"></style>
<style scoped>
.editor { display: grid; gap: 1.25rem; min-width: 0; }
.card :deep(textarea) { width: 100%; line-height: var(--jf-leading-normal); }
</style>

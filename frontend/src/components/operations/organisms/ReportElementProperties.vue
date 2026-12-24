<template>
  <section class="card" aria-labelledby="props-title">
    <h2 id="props-title">Eigenschaften</h2>
    <label class="field">Beschriftung<Textarea :model-value="element.label" rows="2" auto-resize maxlength="200" @update:model-value="set({ label: String($event) })" /></label>
    <label v-if="hasOptions" class="field">Antworten, eine je Zeile<Textarea :model-value="(element.options ?? []).join('\n')" rows="5" auto-resize @change="setOptions(($event.target as HTMLTextAreaElement).value)" /></label>
    <template v-if="element.type === 'number'">
      <label class="field">Einheit<InputText :model-value="element.unit ?? ''" maxlength="20" placeholder="z. B. l" @update:model-value="set({ unit: $event || undefined })" /></label>
      <label class="field">Schrittweite der Tasten<InputNumber :model-value="element.step ?? 1" :min="1" :max="1000" @update:model-value="set({ step: $event ?? 1 })" /></label>
    </template>
    <label v-if="question" class="check"><Checkbox :model-value="Boolean(element.required)" binary @update:model-value="set({ required: $event || undefined })" /> Pflichtangabe</label>
    <div class="field">Nur zeigen, wenn
      <Select :model-value="element.visible_if?.field ?? ''" :options="sourceOptions" option-label="label" option-value="value" aria-label="Frage davor" @update:model-value="setSource" />
      <Select v-if="element.visible_if" :model-value="element.visible_if.equals" :options="sourceAnswers" aria-label="Antwort darauf" @update:model-value="set({ visible_if: { field: element.visible_if.field, equals: $event } })" />
    </div>
    <div v-if="question && targetOptions.length > 1" class="field">So kommt es in MPF an
      <Select :model-value="element.target ?? ''" :options="targetOptions" option-label="label" option-value="value" aria-label="Feld in MPF" @update:model-value="set({ target: $event || undefined })" />
      <p class="muted">{{ element.target ? 'Die Antwort steht im gleichnamigen Feld des Einsatzes.' : 'Die Antwort steht als Satz im Bericht.' }}</p>
    </div>
    <p v-if="element.key" class="muted">Platzhalter in Textbausteinen: {{ placeholder }}</p>
    <div class="row">
      <Button label="Nach oben" icon="pi pi-arrow-up" severity="secondary" text :disabled="first" @click="emit('move', -1)" />
      <Button label="Nach unten" icon="pi pi-arrow-down" severity="secondary" text :disabled="last" @click="emit('move', 1)" />
    </div>
    <Button label="Baustein entfernen" severity="secondary" outlined @click="emit('remove')" />
  </section>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import Button from 'primevue/button'
import Checkbox from 'primevue/checkbox'
import InputNumber from 'primevue/inputnumber'
import InputText from 'primevue/inputtext'
import Select from 'primevue/select'
import Textarea from 'primevue/textarea'
import type { ReportElement, ReportTemplateOptions } from '@/types/operations'
import { choicesOf, isQuestion } from '@/utils/reportSchema'

interface Props {
  element: ReportElement
  /** Elements before this one; visibility may only depend on an earlier answer. */
  earlier: ReportElement[]
  targets: ReportTemplateOptions['targets']
  usedTargets: string[]
  first: boolean
  last: boolean
}
const props = defineProps<Props>()
const emit = defineEmits<{ change: [element: ReportElement]; move: [direction: 1 | -1]; remove: [] }>()

const question = computed(() => isQuestion(props.element))
const hasOptions = computed(() => props.element.type === 'choice' || props.element.type === 'multi')
const sources = computed(() => props.earlier.filter((element) => ['choice', 'multi', 'yesno'].includes(element.type)))
const sourceOptions = computed(() => [{ value: '', label: 'immer' }, ...sources.value.map((element) => ({ value: element.key ?? '', label: element.label }))])
const sourceAnswers = computed(() => {
  const source = sources.value.find((element) => element.key === props.element.visible_if?.field)
  return source ? choicesOf(source) : []
})
const targetOptions = computed(() => {
  const fitting = props.element.type === 'multi'
    ? []
    : props.targets.filter((target) => target.numeric === (props.element.type === 'number') && (target.key === props.element.target || !props.usedTargets.includes(target.key)))
  return [{ value: '', label: 'Im Berichtstext' }, ...fitting.map((target) => ({ value: target.key, label: `Feld „${target.label}“` }))]
})

const placeholder = computed(() => `{${props.element.key}}`)

const set = (patch: Partial<ReportElement>) => emit('change', { ...props.element, ...patch })
const setOptions = (text: string) => set({ options: [...new Set(text.split('\n').map((line) => line.trim()).filter(Boolean))] })
function setSource(field: string) {
  const source = sources.value.find((element) => element.key === field)
  set({ visible_if: source ? { field, equals: choicesOf(source)[0] ?? '' } : undefined })
}
</script>

<style scoped src="./operationCards.css"></style>
<style scoped>
.check { display: flex; align-items: center; gap: var(--jf-space-1); min-height: var(--jf-touch-target); font-size: var(--jf-text-sm); font-weight: var(--jf-weight-semibold); }
</style>

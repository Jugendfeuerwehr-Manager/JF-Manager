<template>
  <div class="questions" :class="{ 'questions--large': large }">
    <template v-for="element in elements" :key="element.id">
      <h3 v-if="element.type === 'heading'">{{ element.label }}</h3>
      <p v-else-if="element.type === 'hint'" class="muted">{{ element.label }}</p>
      <div v-else class="question">
        <StepperField
          v-if="element.type === 'number'" :label="labelOf(element)" :unit="element.unit" :step="element.step" :large="large" :disabled="disabled"
          :model-value="numberOf(element)" @update:model-value="set(element, $event)"
        />
        <template v-else-if="element.type === 'text'">
          <label :for="`q-${element.id}`">{{ labelOf(element) }}</label>
          <textarea :id="`q-${element.id}`" rows="3" maxlength="2000" :value="textOf(element)" :disabled="disabled" @change="set(element, ($event.target as HTMLTextAreaElement).value)"></textarea>
        </template>
        <template v-else>
          <p class="question__label">{{ labelOf(element) }}<span v-if="element.type === 'multi'" class="muted"> · mehrere möglich</span></p>
          <ChoiceChips
            :label="element.label" :options="choicesOf(element)" :multiple="element.type === 'multi'" :large="large" :disabled="disabled"
            :model-value="choiceOf(element)" @update:model-value="set(element, $event)"
          />
        </template>
      </div>
    </template>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import ChoiceChips from '@/components/operations/atoms/ChoiceChips.vue'
import StepperField from '@/components/operations/atoms/StepperField.vue'
import type { ReportAnswer, ReportAnswers, ReportElement, ReportSchema } from '@/types/operations'
import { choicesOf, visibleElements, withAnswer } from '@/utils/reportSchema'

const props = defineProps<{ schema: ReportSchema; answers: ReportAnswers; large?: boolean; disabled?: boolean }>()
const emit = defineEmits<{ change: [answers: ReportAnswers] }>()

const elements = computed(() => visibleElements(props.schema, props.answers))
const labelOf = (element: ReportElement) => `${element.label}${element.required ? ' *' : ''}`
const answerOf = (element: ReportElement) => props.answers[element.key ?? '']

function numberOf(element: ReportElement) {
  const answer = answerOf(element)
  return typeof answer === 'number' ? answer : null
}
function textOf(element: ReportElement) {
  const answer = answerOf(element)
  return typeof answer === 'string' ? answer : ''
}
function choiceOf(element: ReportElement) {
  const answer = answerOf(element)
  return typeof answer === 'number' || answer === undefined ? null : answer
}
function set(element: ReportElement, answer: ReportAnswer | null) {
  if (element.key) emit('change', withAnswer(props.answers, element.key, answer))
}
</script>

<style scoped>
.questions { display: grid; gap: var(--jf-space-2); }
.questions h3 { margin: 0; font-size: var(--jf-text-md); }
.question { display: grid; gap: var(--jf-space-1); }
.question__label, .question label { margin: 0; font-size: var(--jf-text-sm); font-weight: var(--jf-weight-semibold); }
.muted { margin: 0; color: var(--jf-color-text-muted); font-weight: 400; }
textarea { width: 100%; padding: var(--jf-space-1-5); border: 1px solid var(--jf-color-text-muted); border-radius: var(--jf-radius-md); background: var(--jf-color-card); color: var(--jf-color-text); font: inherit; resize: vertical; }
textarea:focus-visible { outline: var(--jf-focus-ring); outline-offset: 2px; }
.questions--large { gap: var(--jf-space-3); }
.questions--large .question__label, .questions--large label { font-size: var(--jf-text-lg); }
.questions--large textarea { border-width: 2px; border-radius: var(--jf-radius-lg); font-size: var(--jf-text-lg); }
</style>

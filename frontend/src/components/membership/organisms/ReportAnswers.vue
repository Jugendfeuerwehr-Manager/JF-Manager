<template>
  <section class="adm-card" aria-label="Aktivitäten">
    <p class="adm-page__lead">
      Im Portal trägst du bei der Antwort eine 1 ein und im anderen Feld eine 0. Ein Ja kommt von selbst, sobald ein
      Dienst dazu passt; du kannst jede Antwort ändern.
    </p>
    <ul class="answers">
      <li v-for="answer in answers" :key="answer.key">
        <div class="answers__text">
          <span :id="`answer-${answer.key}`" class="answers__label">{{ answer.label }}</span>
          <span class="answers__source">{{ source(answer) }}</span>
        </div>
        <div class="answers__choice" role="group" :aria-labelledby="`answer-${answer.key}`">
          <button
            v-for="option in OPTIONS"
            :key="option.label"
            type="button"
            :aria-pressed="answer.value === option.value"
            :disabled="!editable"
            @click="emit('answer', { [answer.key]: option.value })"
          >
            <i v-if="answer.value === option.value" class="pi pi-check" aria-hidden="true"></i>{{ option.label }}
          </button>
          <button
            v-if="editable && answer.manual !== null"
            type="button"
            class="answers__reset"
            title="Eigene Antwort entfernen"
            :aria-label="`Eigene Antwort entfernen: ${answer.label}`"
            @click="emit('answer', { [answer.key]: null })"
          ><i class="pi pi-undo" aria-hidden="true"></i></button>
        </div>
      </li>
    </ul>
    <AdmButton v-if="editable && open.length" icon="pi pi-check" @click="emit('answer', Object.fromEntries(open.map(({ key }) => [key, false])))">
      {{ open.length === 1 ? 'Offene Frage' : `${open.length} offene Fragen` }} mit Nein beantworten
    </AdmButton>
  </section>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import AdmButton from '@/components/admissions/atoms/AdmButton.vue'
import '@/components/admissions/atoms/admPage.css'
import type { ReportAnswer } from '@/types/membership'

const OPTIONS = [{ value: true, label: 'Ja' }, { value: false, label: 'Nein' }]
const props = defineProps<{ answers: ReportAnswer[]; editable: boolean }>()
const emit = defineEmits<{ answer: [answers: Record<string, boolean | null>] }>()

const open = computed(() => props.answers.filter((answer) => answer.value === null))

function source({ manual, services, value }: ReportAnswer) {
  if (manual !== null) return 'von Hand'
  if (services) return services === 1 ? 'aus 1 Dienst' : `aus ${services} Diensten`
  return value === null ? 'offen' : ''
}
</script>

<style scoped>
.answers { margin: var(--jf-space-1) 0; padding: 0; list-style: none; }
.answers li { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: var(--jf-space-0-5) var(--jf-space-2); padding: var(--jf-space-1) 0; border-bottom: 1px solid var(--jf-color-border); }
.answers__text { display: flex; flex: 1 1 16rem; flex-direction: column; min-width: 0; }
.answers__source { font-size: var(--jf-text-sm); color: var(--jf-color-text-muted); }
.answers__choice { display: flex; gap: var(--jf-space-0-5); }
.answers__choice button { display: inline-flex; align-items: center; justify-content: center; gap: 0.35rem; min-width: 4.5rem; min-height: var(--jf-touch-target, 44px); border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-md); background: var(--jf-color-card); color: inherit; font: inherit; cursor: pointer; }
.answers__choice button[aria-pressed='true'] { border-color: var(--jf-color-primary); background: var(--jf-color-selected); color: var(--jf-color-selected-text); font-weight: var(--jf-weight-semibold); }
.answers__choice button:disabled { cursor: default; }
.answers__choice button:focus-visible { outline: var(--jf-focus-ring); }
.answers__choice .answers__reset { min-width: var(--jf-touch-target, 44px); border-color: transparent; }
</style>

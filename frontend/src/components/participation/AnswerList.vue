<script setup lang="ts">
/** People by their answer, open ones first. Works for members and staff alike (answerRows.ts). */
import { computed, ref } from 'vue'
import type { ReasonCategory } from '@/api/participation'
import AnswerListRow from './AnswerListRow.vue'
import { sectionsOf, type Answer, type AnswerGroup, type AnswerRow, type SectionTitles } from './answerRows'

const props = defineProps<{ rows: AnswerRow[], titles: SectionTitles, editable: boolean, busyId: number | null, withNote?: boolean }>()
const emit = defineEmits<{ answer: [row: AnswerRow, answer: Answer, reason?: ReasonCategory, note?: string] }>()

/** The person whose details are unfolded; the page opens it for "Grund angeben". */
const expandedId = defineModel<number | null>('expanded', { default: null })

const SHORT: Record<AnswerGroup, string> = { open: 'Offen', waiting: '', in: '', out: '', unfit: '', other: '' }
const filter = ref<AnswerGroup | 'all'>('all')
const sections = computed(() => sectionsOf(props.rows, props.titles))
const chips = computed(() => [
  { value: 'all' as const, label: 'Alle', count: props.rows.length },
  ...sections.value
    .filter(section => section.group !== 'other' && section.group !== 'unfit')
    .map(section => ({ value: section.group, label: SHORT[section.group] || section.title, count: section.rows.length })),
])
// The last person of a group may have moved on; then everybody is shown again.
const active = computed(() => (chips.value.some(chip => chip.value === filter.value) ? filter.value : 'all'))
const shown = computed(() => (active.value === 'all' ? sections.value : sections.value.filter(section => section.group === active.value)))

const toggle = (row: AnswerRow) => { expandedId.value = expandedId.value === row.id ? null : row.id }
</script>

<template>
  <div class="answers">
    <div v-if="chips.length > 2" class="answers__chips" role="group" aria-label="Anzeigen">
      <button v-for="chip in chips" :key="chip.value" type="button" :aria-pressed="active === chip.value" @click="filter = chip.value">
        {{ chip.label }} <span>{{ chip.count }}</span>
      </button>
    </div>
    <section v-for="section in shown" :key="section.group" class="answers__section" :aria-labelledby="`answers-${section.group}`">
      <h3 :id="`answers-${section.group}`">{{ section.title }} <span>{{ section.rows.length }}</span></h3>
      <ul>
        <AnswerListRow
          v-for="row in section.rows"
          :key="row.id"
          :row="row"
          :editable="editable"
          :expanded="expandedId === row.id"
          :busy="busyId === row.id"
          :disabled="busyId !== null"
          :with-note="withNote"
          @toggle="toggle(row)"
          @answer="(answer, reason, note) => emit('answer', row, answer, reason, note)"
        />
      </ul>
    </section>
  </div>
</template>

<style scoped>
.answers { display: grid; gap: var(--jf-space-2); min-width: 0; }
.answers__chips { display: flex; gap: var(--jf-space-1); overflow-x: auto; padding: 2px; scrollbar-width: none; }
.answers__chips button { flex: none; min-height: var(--jf-touch-target); padding: 0 var(--jf-space-2); border: 1px solid var(--jf-color-border); border-radius: 999px; background: var(--jf-color-card); color: var(--jf-color-text); font: inherit; font-size: var(--jf-text-sm); font-weight: var(--jf-weight-semibold); cursor: pointer; }
.answers__chips button[aria-pressed='true'] { border-color: var(--jf-color-primary); background: var(--jf-color-selected); color: var(--jf-color-selected-text); }
.answers__chips button:focus-visible { outline: var(--jf-focus-ring); }
.answers__section h3 { margin: 0 0 var(--jf-space-1); font-size: var(--jf-text-md); }
.answers__section h3 span, .answers__chips span { color: var(--jf-color-text-muted); font-weight: var(--jf-weight-medium); }
.answers__chips button[aria-pressed='true'] span { color: inherit; }
.answers__section ul { margin: 0; padding: 0; list-style: none; overflow: hidden; border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-lg); background: var(--jf-color-card); }
</style>

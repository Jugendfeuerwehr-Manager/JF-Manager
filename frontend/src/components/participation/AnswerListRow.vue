<script setup lang="ts">
/** One person: open answers have both buttons in reach, given answers unfold for changes and the reason. */
import { computed, ref, watch } from 'vue'
import Button from 'primevue/button'
import StatusBadge from '@/components/common/StatusBadge.vue'
import type { ReasonCategory } from '@/api/participation'
import type { Answer, AnswerRow } from './answerRows'
import { REASON_OPTIONS, reasonLabel } from './registrationLabels'

const props = defineProps<{ row: AnswerRow, editable: boolean, expanded: boolean, busy: boolean, disabled: boolean, withNote?: boolean }>()
const emit = defineEmits<{
  toggle: []
  answer: [answer: Answer, reason?: ReasonCategory, note?: string]
}>()

const isOpen = computed(() => props.row.group === 'open')
const canEditReason = computed(() => props.editable && props.row.group === 'out' && props.row.badge.label !== 'Nicht berücksichtigt')
const line = computed(() => [props.row.reason ? reasonLabel(props.row.reason) : '', props.row.note ?? '', ...props.row.hints].filter(Boolean).join(' · '))
const expandable = computed(() => props.editable && !isOpen.value && (canEditReason.value || !!props.row.yes || !!props.row.no))

const note = ref(props.row.note ?? '')
watch(() => props.row.note, value => { note.value = value ?? '' })

function chooseReason(reason: ReasonCategory) {
  emit('answer', 'no', props.row.reason === reason ? '' : reason, note.value.trim())
}
function saveNote() {
  if (note.value.trim() === (props.row.note ?? '')) return
  emit('answer', 'no', props.row.reason, note.value.trim())
}
</script>

<template>
  <li class="answer" :data-answer="row.id">
    <component
      :is="expandable ? 'button' : 'div'"
      class="answer__person"
      :type="expandable ? 'button' : undefined"
      :aria-expanded="expandable ? expanded : undefined"
      @click="expandable && emit('toggle')"
    >
      <span class="answer__text">
        <span class="answer__name">{{ row.name }}</span>
        <span v-if="line" class="answer__line">{{ line }}</span>
        <span v-for="warning in row.warnings" :key="warning" class="answer__warning"><i class="pi pi-exclamation-triangle" aria-hidden="true"></i>{{ warning }}</span>
      </span>
      <StatusBadge v-if="!isOpen" v-bind="row.badge" />
      <i v-if="expandable" class="pi pi-chevron-down answer__chevron" :class="{ 'answer__chevron--up': expanded }" aria-hidden="true"></i>
    </component>

    <div v-if="isOpen && editable" class="answer__buttons">
      <button v-if="row.yes" type="button" class="answer__yes" :aria-label="`${row.name}: ${row.yes}`" :title="row.yes" :disabled="disabled" @click="emit('answer', 'yes')">
        <i :class="busy ? 'pi pi-spin pi-spinner' : 'pi pi-check'" aria-hidden="true"></i>
      </button>
      <button v-if="row.no" type="button" class="answer__no" :aria-label="`${row.name}: ${row.no}`" :title="row.no" :disabled="disabled" @click="emit('answer', 'no')">
        <i class="pi pi-times" aria-hidden="true"></i>
      </button>
    </div>

    <div v-if="expandable && expanded" class="answer__more">
      <template v-if="canEditReason">
        <span :id="`answer-reason-${row.id}`" class="answer__label">Grund (freiwillig)</span>
        <div class="answer__reasons" role="group" :aria-labelledby="`answer-reason-${row.id}`">
          <button v-for="option in REASON_OPTIONS.filter(o => o.value)" :key="option.value" type="button" :aria-pressed="row.reason === option.value" :disabled="disabled" @click="chooseReason(option.value)">{{ option.label }}</button>
        </div>
        <template v-if="withNote">
          <label :for="`answer-note-${row.id}`" class="answer__label">Kurzer Hinweis (freiwillig)</label>
          <input :id="`answer-note-${row.id}`" v-model="note" maxlength="200" :disabled="disabled" @change="saveNote">
        </template>
      </template>
      <div v-if="row.yes || row.no" class="answer__actions">
        <Button v-if="row.yes" :label="row.yes" icon="pi pi-check" severity="secondary" outlined :loading="busy" :disabled="disabled" @click="emit('answer', 'yes')" />
        <Button v-if="row.no" :label="row.no" icon="pi pi-times" severity="secondary" outlined :loading="busy" :disabled="disabled" @click="emit('answer', 'no')" />
      </div>
    </div>
  </li>
</template>

<style scoped>
.answer { display: flex; flex-wrap: wrap; align-items: center; min-height: 56px; border-top: 1px solid var(--jf-color-border); }
.answer:first-child { border-top: 0; }
.answer__person { flex: 1 1 0; display: flex; align-items: center; gap: var(--jf-space-1); min-width: 0; min-height: 56px; padding: var(--jf-space-1) var(--jf-space-2); border: 0; background: transparent; color: inherit; font: inherit; text-align: left; }
button.answer__person { cursor: pointer; }
button.answer__person:hover { background: var(--surface-hover); }
.answer__text { flex: 1; display: grid; gap: 2px; min-width: 0; overflow-wrap: anywhere; }
.answer__name { font-weight: var(--jf-weight-semibold); }
.answer__line { color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); }
.answer__warning { color: var(--jf-color-warning); font-size: var(--jf-text-sm); }
.answer__warning i { margin-right: var(--jf-space-0-5); }
.answer__chevron { color: var(--jf-color-text-muted); transition: transform var(--jf-duration); }
.answer__chevron--up { transform: rotate(180deg); }
.answer__buttons { display: flex; gap: var(--jf-space-1); padding-right: var(--jf-space-1-5); }
.answer__buttons button { display: grid; place-items: center; width: var(--jf-touch-target); height: var(--jf-touch-target); border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-md); background: var(--jf-color-card); cursor: pointer; }
.answer__yes { color: var(--jf-color-success); }
.answer__no { color: var(--jf-color-danger); }
.answer__yes:hover:not(:disabled) { background: var(--jf-color-success-surface); }
.answer__no:hover:not(:disabled) { background: var(--jf-color-danger-surface); }
.answer button:disabled { opacity: 0.6; cursor: default; }
.answer button:focus-visible, .answer input:focus-visible { outline: var(--jf-focus-ring); outline-offset: -2px; }
.answer__more { flex: 1 0 100%; display: grid; gap: var(--jf-space-1); padding: var(--jf-space-1) var(--jf-space-2) var(--jf-space-2); }
.answer__label { color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); }
.answer__reasons, .answer__actions { display: flex; flex-wrap: wrap; gap: var(--jf-space-1); }
.answer__reasons button { min-height: var(--jf-touch-target); padding: 0 var(--jf-space-1-5); border: 1px solid var(--jf-color-border); border-radius: 999px; background: var(--jf-color-card); color: var(--jf-color-text); font: inherit; font-size: var(--jf-text-sm); cursor: pointer; }
.answer__reasons button[aria-pressed='true'] { border-color: var(--jf-color-primary); background: var(--jf-color-selected); color: var(--jf-color-selected-text); font-weight: var(--jf-weight-semibold); }
.answer__more input { min-height: var(--jf-touch-target); max-width: 28rem; width: 100%; box-sizing: border-box; padding: 0 var(--jf-space-1-5); border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-sm); background: var(--jf-color-card); color: var(--jf-color-text); font: inherit; }
.answer__actions :deep(.p-button) { min-height: var(--jf-touch-target); }
</style>

<template>
  <section aria-labelledby="step-submit">
    <h2 id="step-submit">Kurz prüfen und absenden</h2>
    <p v-if="report.status === 'submitted'" class="sent" role="status"><i class="pi pi-check" aria-hidden="true"></i> Abgesendet. Der Bericht liegt bei der Einsatzleitung.</p>
    <dl class="tile summary">
      <div v-for="row in summary" :key="row.label"><dt>{{ row.label }}</dt><dd>{{ row.text }}</dd></div>
    </dl>
    <label class="note">Noch etwas für die Einsatzleitung?
      <textarea class="tile" rows="3" maxlength="2000" :value="draft.text" :disabled="disabled" @input="emit('text', ($event.target as HTMLTextAreaElement).value)"></textarea>
    </label>
    <ul v-if="open.length" class="open" role="status">
      <li v-for="item in open" :key="item"><i class="pi pi-exclamation-circle" aria-hidden="true"></i> {{ item }}</li>
    </ul>
  </section>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import type { VehicleReport, VehicleReportDraft } from '@/types/operations'
import { toClock } from '@/utils/operationTime'
import { answerText, isQuestion, visibleElements } from '@/utils/reportSchema'

const props = defineProps<{ report: VehicleReport; draft: VehicleReportDraft; names: Map<number, string>; open: string[]; disabled?: boolean }>()
const emit = defineEmits<{ text: [text: string] }>()

const summary = computed(() => {
  const { crew, times, respiratory, equipment, problems, answers } = props.draft
  const span = [times.departed_at, times.returned_at].map(toClock)
  const users = [...new Set(respiratory.map((entry) => props.names.get(entry.member)))]
  const questions = visibleElements(props.report.schema, answers).filter(isQuestion)
  return [
    { label: 'Besatzung', text: `${crew.length} von ${props.report.seats.length} Plätzen` },
    { label: 'Zeiten', text: span.some(Boolean) ? `${span[0] || 'offen'} bis ${span[1] || 'offen'}` : 'nicht erfasst' },
    { label: 'Kilometer', text: times.kilometres === null ? 'nicht erfasst' : `${times.kilometres.replace('.', ',')} km` },
    { label: 'Atemschutz', text: users.length ? users.join(', ') : 'niemand' },
    ...questions.map((element) => ({ label: element.label, text: answerText(element, answers[element.key ?? '']) || 'keine Angabe' })),
    { label: 'Geräte zur Prüfung', text: equipment.length ? String(equipment.length) : 'keine' },
    { label: 'Mängel und Fehlendes', text: problems.length ? String(problems.length) : 'keine' },
  ]
})
</script>

<style scoped src="./vehicleReport.css"></style>
<style scoped>
.summary { margin: 0; display: grid; gap: var(--jf-space-1); padding: var(--jf-space-2) var(--jf-space-3); font-size: var(--jf-text-lg); }
.summary div { display: grid; grid-template-columns: minmax(7rem, 14rem) minmax(0, 1fr); gap: var(--jf-space-1-5); }
dt { color: var(--jf-color-text-muted); }
dd { margin: 0; font-weight: var(--jf-weight-semibold); overflow-wrap: break-word; hyphens: auto; }
.note { display: grid; gap: var(--jf-space-1); font-size: var(--jf-text-lg); font-weight: var(--jf-weight-semibold); }
textarea { width: 100%; padding: var(--jf-space-1-5); font-size: var(--jf-text-lg); resize: vertical; }
.open { list-style: none; margin: 0; padding: 0; display: grid; gap: var(--jf-space-0-5); color: var(--jf-color-warning); font-size: var(--jf-text-md); font-weight: var(--jf-weight-semibold); }
@media (max-width: 767px) {
  .summary { padding: var(--jf-space-1-5) var(--jf-space-2); font-size: var(--jf-text-md); }
  .summary div { grid-template-columns: 7.5rem minmax(0, 1fr); }
}
.sent { margin: 0; color: var(--jf-color-success); font-size: var(--jf-text-xl); font-weight: var(--jf-weight-bold); }
</style>

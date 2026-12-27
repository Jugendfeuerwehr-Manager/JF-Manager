<template>
  <PortalSheet :title="person.full_name" :subtitle="subtitle" title-id="report-person-title" @close="emit('close')">
    <ReportTiles :tiles="tiles" />
    <div v-if="person.warnings.length" class="warnings">
      <StatusBadge v-for="warning in person.warnings" :key="warning" severity="warning" :label="warningLabel(warning, person)" />
    </div>
    <p v-if="person.trend" class="note">Verlauf innerhalb des Zeitraums: {{ trendText(person) }}.</p>

    <ul class="entries" aria-label="Dienste">
      <li v-for="entry in entries" :key="entry.service.id">
        <AttendanceMark :state="entry.state" />
        <span class="entries__text">
          <strong>{{ serviceTopic(entry.service) }}</strong>
          <span class="note">{{ serviceDay(entry.service) }}<template v-if="entry.service.place"> · {{ entry.service.place }}</template></span>
        </span>
        <span class="note" aria-hidden="true">{{ ENTRY_LABELS[entry.state] }}</span>
      </li>
    </ul>

    <p v-if="error" role="alert" class="error"><i class="pi pi-exclamation-triangle" aria-hidden="true"></i> {{ error }}</p>
    <div class="actions">
      <Button label="Schließen" severity="secondary" outlined @click="emit('close')" />
      <Button label="Nachweis als PDF" icon="pi pi-file-pdf" :loading="creating" @click="download" />
    </div>
  </PortalSheet>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import Button from 'primevue/button'
import StatusBadge from '@/components/common/StatusBadge.vue'
import PortalSheet from '@/components/portal/PortalSheet.vue'
import AttendanceMark from '@/components/servicebook/atoms/AttendanceMark.vue'
import ReportTiles, { type ReportTile } from '@/components/servicebook/molecules/ReportTiles.vue'
import { useAttendanceReportPdf } from '@/composables/useAttendanceReportPdf'
import type { AttendanceReport, AttendanceReportPerson } from '@/types/servicebook'
import { ENTRY_LABELS, entryState, formatNumber, serviceDay, serviceTopic, trendText, warningLabel } from '@/utils/attendanceReport'
import { downloadBlob } from '@/utils/downloadBlob'
import { formatDay, formatRate } from '@/utils/reportPeriod'

const props = defineProps<{ report: AttendanceReport; person: AttendanceReportPerson }>()
const emit = defineEmits<{ close: [] }>()
const { createPdf, pdfFilename } = useAttendanceReportPdf()
const creating = ref(false)
const error = ref('')

const subtitle = computed(() => {
  const { date_from, date_to } = props.report.period
  return [...props.person.groups, `${formatDay(date_from)} bis ${formatDay(date_to)}`].join(', ')
})
const tiles = computed<ReportTile[]>(() => [
  { label: 'Teilnahmequote', value: formatRate(props.person.rate) },
  { label: 'Anwesend', value: `${props.person.present} von ${props.person.recorded}` },
  { label: 'Entschuldigt / gefehlt', value: `${props.person.excused} / ${props.person.absent}` },
  { label: 'Stunden', value: formatNumber(props.person.hours) },
])
const entries = computed(() => props.report.services.items.flatMap((service, index) => {
  const state = entryState(props.person, index)
  return state ? [{ service, state }] : []
}).reverse())

async function download() {
  creating.value = true
  error.value = ''
  try {
    downloadBlob(await createPdf({ people: 'both', person: props.person }), pdfFilename(props.person))
  } catch {
    error.value = 'Das PDF konnte nicht erstellt werden. Bitte erneut versuchen.'
  } finally {
    creating.value = false
  }
}
</script>

<style scoped>
.warnings { display: flex; flex-wrap: wrap; gap: var(--jf-space-0-5); }
.note { margin: 0; font-size: var(--jf-text-sm); color: var(--jf-color-text-muted); }
.entries { margin: 0; padding: 0; list-style: none; }
.entries li { display: flex; align-items: center; gap: var(--jf-space-1); padding: var(--jf-space-1) 0; border-bottom: 1px solid var(--jf-color-border); }
.entries__text { flex: 1; display: flex; flex-direction: column; min-width: 0; }
.error { margin: 0; color: var(--jf-color-danger); }
.actions { position: sticky; bottom: calc(-24px - env(safe-area-inset-bottom)); display: flex; gap: var(--jf-space-1); padding: var(--jf-space-1) 0; background: var(--p-content-background); }
.actions > * { flex: 1; min-height: var(--jf-touch-target); }
</style>

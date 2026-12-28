<template>
  <div class="overview">
    <ReportTiles :tiles="tiles" />
    <button v-if="main.summary.with_warnings" type="button" class="overview__warnings" @click="emit('warnings')">
      <i class="pi pi-exclamation-triangle" aria-hidden="true"></i>
      <span>{{ main.summary.with_warnings === 1 ? 'Eine Person fällt' : `${main.summary.with_warnings} Personen fallen` }} durch geringe oder sinkende Teilnahme auf</span>
      <i class="pi pi-chevron-right" aria-hidden="true"></i>
    </button>

    <ReportCard
      title="Teilnahme je Monat"
      :subtitle="`${labels[mainKey]}${second ? ` ohne ${labels.staff}` : ''}, Anteil „anwesend“ an allen erfassten Einträgen`"
    >
      <AttendanceMonthChart
        :months="main.months"
        :previous="before?.months"
        label="Teilnahmequote"
        caption="Monate ohne Einträge sind mit – markiert."
      />
    </ReportCard>

    <ReportCard :title="`Alle Einträge: ${labels[mainKey]}`">
      <AttendanceStrip :counts="main.summary" />
    </ReportCard>

    <ReportCard v-if="second" :title="labels.staff" subtitle="Eigene Auswertung, zählt nicht zur Quote darüber.">
      <ReportTiles :tiles="staffTiles" />
    </ReportCard>

    <div class="overview__columns">
      <ReportCard v-if="main.departments.length > 1" title="Abteilungen im Vergleich">
        <BreakdownTable label="Abteilung" :rows="main.departments" fallback="Ohne Abteilung" />
      </ReportCard>
      <ReportCard title="Wo die Dienste stattfanden">
        <BreakdownTable label="Ort" :rows="main.places" fallback="Ohne Ort" :services="places" />
      </ReportCard>
      <ReportCard v-if="main.groups.length" title="Gruppen im Vergleich" subtitle="Es zählt die heutige Gruppe.">
        <BreakdownTable label="Gruppe" :rows="main.groups" fallback="Ohne Gruppe" />
      </ReportCard>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import AttendanceMonthChart from '@/components/servicebook/molecules/AttendanceMonthChart.vue'
import AttendanceStrip from '@/components/servicebook/molecules/AttendanceStrip.vue'
import BreakdownTable from '@/components/servicebook/molecules/BreakdownTable.vue'
import ReportCard from '@/components/servicebook/molecules/ReportCard.vue'
import ReportTiles, { type ReportTile } from '@/components/servicebook/molecules/ReportTiles.vue'
import type { AttendanceReport } from '@/types/servicebook'
import {
  comparable,
  compareRates,
  comparison,
  formatNumber,
  reportParts,
  servicesPerPlace,
  type ReportGroupKey,
  type ReportPeople,
} from '@/utils/attendanceReport'
import { formatRate } from '@/utils/reportPeriod'

const props = defineProps<{
  report: AttendanceReport
  previous: AttendanceReport | null
  people: ReportPeople
  labels: Record<ReportGroupKey, string>
}>()
const emit = defineEmits<{ warnings: [] }>()

const mainKey = computed(() => reportParts(props.people).main)
const main = computed(() => props.report[mainKey.value])
const before = computed(() => comparable(props.previous, mainKey.value))
const second = computed(() => (reportParts(props.people).second && props.report.staff.people.length ? props.report.staff : null))
const places = computed(() => servicesPerPlace(props.report.services.items))

const tiles = computed<ReportTile[]>(() => {
  const { services } = props.report
  const old = before.value && props.previous
  return [
    {
      label: 'Teilnahmequote',
      value: formatRate(main.value.summary.rate),
      hint: before.value ? compareRates(main.value.summary.rate, before.value.summary.rate) : `${formatNumber(main.value.summary.recorded)} erfasste Einträge`,
    },
    { label: 'Dienste', value: formatNumber(services.count), hint: old ? comparison(services.count, old.services.count) : undefined },
    { label: 'Stunden Dienstzeit', value: formatNumber(services.hours), hint: old ? comparison(services.hours, old.services.hours) : undefined },
    {
      label: props.labels[mainKey.value],
      value: formatNumber(main.value.summary.people),
      hint: before.value ? comparison(main.value.summary.people, before.value.summary.people) : 'mit mindestens einem Eintrag',
    },
  ]
})

const staffTiles = computed<ReportTile[]>(() => {
  const staff = props.report.staff
  const old = comparable(props.previous, 'staff')
  return [
    { label: 'Teilnahmequote', value: formatRate(staff.summary.rate), hint: old ? compareRates(staff.summary.rate, old.summary.rate) : undefined },
    { label: 'Personen', value: formatNumber(staff.summary.people), hint: 'mit mindestens einem Eintrag' },
    { label: 'Geleistete Stunden', value: formatNumber(staff.summary.hours), hint: old ? comparison(staff.summary.hours, old.summary.hours) : undefined },
    {
      label: 'Im Schnitt je Dienst',
      value: formatNumber(props.report.services.count ? staff.summary.present / props.report.services.count : 0),
      hint: 'anwesend',
    },
  ]
})
</script>

<style scoped>
.overview { display: flex; flex-direction: column; gap: var(--jf-space-2); }
.overview__columns { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 22rem), 1fr)); gap: var(--jf-space-2); align-items: start; }
.overview__warnings { display: flex; align-items: center; gap: var(--jf-space-1); min-height: var(--jf-touch-target); padding: var(--jf-space-1) var(--jf-space-2); border: 0; border-radius: var(--jf-radius-lg); background: var(--jf-color-warning-surface); color: var(--jf-color-warning); font: inherit; font-weight: var(--jf-weight-semibold); text-align: left; cursor: pointer; }
.overview__warnings span { flex: 1; }
.overview__warnings:focus-visible { outline: var(--jf-focus-ring); outline-offset: 2px; }
</style>

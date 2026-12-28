<template>
  <ReportCard title="Dienste" :subtitle="`${report.services.count} ${report.services.count === 1 ? 'Dienst' : 'Dienste'} im Zeitraum, neueste zuerst`">
    <ul v-if="isMobile" class="cards">
      <li v-for="row in rows" :key="row.service.id">
        <RouterLink :to="{ name: 'service-attendance', params: { id: row.service.id } }" class="card">
          <span class="card__top"><strong>{{ serviceTopic(row.service) }}</strong><strong>{{ row.rate }}</strong></span>
          <span class="card__meta">{{ serviceDay(row.service) }}<template v-if="row.service.place"> · {{ row.service.place }}</template></span>
          <span class="card__meta">{{ labels[mainKey] }}: {{ row.main }}<template v-if="second"> · {{ labels.staff }}: {{ row.staff }}</template></span>
        </RouterLink>
      </li>
    </ul>
    <div v-else class="table-wrap">
      <table>
        <thead>
          <tr>
            <th scope="col">Datum</th>
            <th scope="col">Thema</th>
            <th scope="col">Ort</th>
            <th scope="col" class="num">Stunden</th>
            <th scope="col" class="num">{{ labels[mainKey] }}</th>
            <th scope="col" class="num">Quote</th>
            <th v-if="second" scope="col" class="num">{{ labels.staff }}</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="row in rows" :key="row.service.id">
            <td class="day">{{ serviceDay(row.service) }}</td>
            <th scope="row"><RouterLink :to="{ name: 'service-attendance', params: { id: row.service.id } }">{{ serviceTopic(row.service) }}</RouterLink></th>
            <td>{{ row.service.place || '–' }}</td>
            <td class="num">{{ formatNumber(row.service.hours) }}</td>
            <td class="num">{{ row.main }}</td>
            <td class="num strong">{{ row.rate }}</td>
            <td v-if="second" class="num">{{ row.staff }}</td>
          </tr>
        </tbody>
      </table>
    </div>
  </ReportCard>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { RouterLink } from 'vue-router'
import ReportCard from '@/components/servicebook/molecules/ReportCard.vue'
import { useMobile } from '@/composables/useMobile'
import type { AttendanceReport } from '@/types/servicebook'
import { formatNumber, reportParts, serviceDay, serviceTopic, type ReportGroupKey, type ReportPeople } from '@/utils/attendanceReport'
import { formatRate } from '@/utils/reportPeriod'

const props = defineProps<{ report: AttendanceReport; people: ReportPeople; labels: Record<ReportGroupKey, string> }>()
const { isMobile } = useMobile()
const mainKey = computed(() => reportParts(props.people).main)
const second = computed(() => reportParts(props.people).second !== null && props.report.staff.people.length > 0)

function attended(key: ReportGroupKey, index: number): string {
  const counts = props.report[key].services[index]!
  return counts.recorded ? `${counts.present} von ${counts.recorded}` : '–'
}

const rows = computed(() => props.report.services.items.map((service, index) => {
  const counts = props.report[mainKey.value].services[index]!
  return {
    service,
    main: attended(mainKey.value, index),
    staff: attended('staff', index),
    rate: formatRate(counts.recorded ? (100 * counts.present) / counts.recorded : null),
  }
}).reverse())
</script>

<style scoped>
.table-wrap { overflow-x: auto; }
table { width: 100%; border-collapse: collapse; font-size: var(--jf-text-sm); }
th, td { padding: var(--jf-space-0-5) var(--jf-space-1); border-bottom: 1px solid var(--jf-color-border); text-align: left; }
thead th { font-size: var(--jf-text-xs); font-weight: var(--jf-weight-semibold); color: var(--jf-color-text-muted); white-space: nowrap; }
tbody th a { display: inline-flex; align-items: center; min-height: var(--jf-touch-target); color: var(--jf-color-primary); font-weight: var(--jf-weight-semibold); text-decoration: none; }
tbody th a:hover { text-decoration: underline; }
a:focus-visible { outline: var(--jf-focus-ring); outline-offset: 2px; }
.num { text-align: right; font-variant-numeric: tabular-nums; white-space: nowrap; }
.day { white-space: nowrap; }
.strong { font-weight: var(--jf-weight-semibold); }
.cards { display: flex; flex-direction: column; gap: var(--jf-space-1); margin: 0; padding: 0; list-style: none; }
.card { display: flex; flex-direction: column; gap: var(--jf-space-0-5); padding: var(--jf-space-1-5); border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-md); color: var(--jf-color-text); text-decoration: none; }
.card__top { display: flex; justify-content: space-between; gap: var(--jf-space-1); }
.card__meta { font-size: var(--jf-text-sm); color: var(--jf-color-text-muted); }
</style>

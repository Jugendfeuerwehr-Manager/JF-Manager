<template>
  <ReportCard :title="title" subtitle="Name antippen für alle Dienste dieser Person.">
    <StateView
      v-if="!people.length"
      kind="empty"
      :title="onlyWarnings ? 'Keine Hinweise' : 'Keine Einträge im Zeitraum'"
      :message="onlyWarnings ? 'Im gewählten Zeitraum fällt niemand auf.' : 'Für diesen Zeitraum wurde noch keine Anwesenheit erfasst.'"
    />

    <ul v-else-if="isMobile" class="cards">
      <li v-for="person in people" :key="person.id">
        <button type="button" class="card" @click="emit('select', person)">
          <span class="card__top"><strong>{{ person.list_name }}</strong><strong>{{ formatRate(person.rate) }}</strong></span>
          <RateBar :rate="person.rate" />
          <span class="card__meta">
            {{ person.present }} von {{ person.recorded }} anwesend · {{ formatNumber(person.hours) }} Std.<template v-if="rates"> · Vorjahr {{ formatRate(rates.get(person.id) ?? null) }}</template>
          </span>
          <span v-if="person.warnings.length" class="warnings">
            <StatusBadge v-for="warning in person.warnings" :key="warning" severity="warning" :label="warningLabel(warning, person)" />
          </span>
        </button>
      </li>
    </ul>

    <div v-else class="table-wrap">
      <table>
        <thead>
          <tr>
            <th scope="col">Name</th>
            <th v-if="withGroups" scope="col">Gruppe</th>
            <th scope="col" class="num">Quote</th>
            <td></td>
            <th v-if="rates" scope="col" class="num">Vorjahr</th>
            <th scope="col" class="num">Anwesend</th>
            <th scope="col" class="num">Entschuldigt</th>
            <th scope="col" class="num">Gefehlt</th>
            <th scope="col" class="num">Stunden</th>
            <th scope="col">Hinweise</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="person in people" :key="person.id">
            <th scope="row"><button type="button" class="name" @click="emit('select', person)">{{ person.list_name }}</button></th>
            <td v-if="withGroups">{{ person.groups.join(', ') || '–' }}</td>
            <td class="num strong">{{ formatRate(person.rate) }}</td>
            <td><RateBar :rate="person.rate" /></td>
            <td v-if="rates" class="num">{{ formatRate(rates.get(person.id) ?? null) }}</td>
            <td class="num">{{ person.present }} von {{ person.recorded }}</td>
            <td class="num">{{ person.excused }}</td>
            <td class="num">{{ person.absent }}</td>
            <td class="num">{{ formatNumber(person.hours) }}</td>
            <td>
              <div class="warnings">
                <StatusBadge v-for="warning in person.warnings" :key="warning" severity="warning" :label="warningLabel(warning, person)" />
              </div>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
  </ReportCard>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import StateView from '@/components/common/StateView.vue'
import StatusBadge from '@/components/common/StatusBadge.vue'
import RateBar from '@/components/servicebook/atoms/RateBar.vue'
import ReportCard from '@/components/servicebook/molecules/ReportCard.vue'
import { useMobile } from '@/composables/useMobile'
import type { AttendanceReportGroup, AttendanceReportPerson } from '@/types/servicebook'
import { formatNumber, warningLabel } from '@/utils/attendanceReport'
import { formatRate } from '@/utils/reportPeriod'

export type PeopleSort = 'name' | 'high' | 'low'

const props = defineProps<{
  title: string
  group: AttendanceReportGroup
  previous: AttendanceReportGroup | null
  sort: PeopleSort
  onlyWarnings: boolean
}>()
const emit = defineEmits<{ select: [person: AttendanceReportPerson] }>()
const { isMobile } = useMobile()

const withGroups = computed(() => props.group.people.some((person) => person.groups.length))
const rates = computed(() => (props.previous ? new Map(props.previous.people.map((person) => [person.id, person.rate])) : null))
const people = computed(() => {
  const list = props.group.people.filter((person) => !props.onlyWarnings || person.warnings.length)
  // The server already sorts by name; equal rates keep that order.
  if (props.sort === 'name') return list
  const direction = props.sort === 'low' ? 1 : -1
  return list.sort((a, b) => direction * ((a.rate ?? 0) - (b.rate ?? 0)))
})
</script>

<style scoped>
.table-wrap { overflow-x: auto; }
table { width: 100%; border-collapse: collapse; font-size: var(--jf-text-sm); }
th, td { padding: var(--jf-space-0-5) var(--jf-space-1); border-bottom: 1px solid var(--jf-color-border); text-align: left; }
thead th { font-size: var(--jf-text-xs); font-weight: var(--jf-weight-semibold); color: var(--jf-color-text-muted); white-space: nowrap; }
tbody th { font-weight: var(--jf-weight-medium); }
.num { text-align: right; font-variant-numeric: tabular-nums; white-space: nowrap; }
.strong { font-weight: var(--jf-weight-semibold); }
.name { min-height: var(--jf-touch-target); padding: 0; border: 0; background: none; color: var(--jf-color-primary); font: inherit; font-weight: var(--jf-weight-semibold); text-align: left; cursor: pointer; }
.name:hover { text-decoration: underline; }
.name:focus-visible, .card:focus-visible { outline: var(--jf-focus-ring); outline-offset: 2px; }
.warnings { display: flex; flex-wrap: wrap; gap: var(--jf-space-0-5); }
.cards { display: flex; flex-direction: column; gap: var(--jf-space-1); margin: 0; padding: 0; list-style: none; }
.card { display: flex; flex-direction: column; gap: var(--jf-space-1); width: 100%; padding: var(--jf-space-1-5); border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-md); background: none; color: var(--jf-color-text); font: inherit; text-align: left; cursor: pointer; }
.card__top { display: flex; justify-content: space-between; gap: var(--jf-space-1); }
.card__meta { font-size: var(--jf-text-sm); color: var(--jf-color-text-muted); }
</style>

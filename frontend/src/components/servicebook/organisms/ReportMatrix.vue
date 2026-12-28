<template>
  <div class="matrix">
    <p class="matrix__detail" role="status">{{ detail || 'Eintrag antippen: Datum, Thema und Ort erscheinen hier.' }}</p>
    <ReportCard v-for="matrix in matrices" :key="matrix.id ?? 'none'" :title="departmentName(matrix.id)">
      <ul class="matrix__legend" aria-label="Legende">
        <li v-for="state in STATES" :key="state"><AttendanceMark :state="state" /><span aria-hidden="true">{{ ENTRY_LABELS[state] }}</span></li>
        <li>leer: kein Eintrag</li>
      </ul>
      <!-- Hover and tap only repeat what the row and column heads already say. -->
      <div class="matrix__scroll" tabindex="0" role="region" :aria-label="`Raster ${departmentName(matrix.id)}`" @click="show" @mouseover="show">
        <table>
          <thead>
            <tr>
              <th scope="col" class="matrix__name">Name</th>
              <th v-for="column in matrix.columns" :key="column" scope="col" :class="{ 'is-month': monthStarts.has(column) }">
                <span class="matrix__topic">{{ serviceTopic(items[column]!) }}</span>
                <span class="matrix__day">{{ items[column]!.start.slice(8, 10) }}.</span>
                <span class="matrix__month">{{ formatMonth(items[column]!.start.slice(0, 7)).split(' ')[0] }}</span>
              </th>
            </tr>
          </thead>
          <template v-for="key in (['members', 'staff'] as const)" :key="key">
            <tbody v-if="matrix[key].length">
              <tr v-if="key === 'staff' && matrix.members.length" class="matrix__part">
                <th scope="rowgroup" class="matrix__name">{{ labels.staff }}</th>
                <td :colspan="matrix.columns.length"></td>
              </tr>
              <tr v-for="person in matrix[key]" :key="person.id">
                <th scope="row" class="matrix__name">
                  <button type="button" @click.stop="emit('select', person)">{{ person.list_name }}</button>
                </th>
                <td v-for="column in matrix.columns" :key="column" :class="{ 'is-month': monthStarts.has(column) }" :data-person="`${key}:${person.id}`" :data-column="column">
                  <AttendanceMark v-if="entryState(person, column)" :state="entryState(person, column)!" />
                </td>
              </tr>
              <tr class="matrix__sum">
                <th scope="row" class="matrix__name">{{ labels[key] }} anwesend</th>
                <td v-for="column in matrix.columns" :key="column" :class="{ 'is-month': monthStarts.has(column) }">
                  {{ report[key].services[column]!.recorded ? report[key].services[column]!.present : '' }}
                </td>
              </tr>
            </tbody>
          </template>
        </table>
      </div>
    </ReportCard>
  </div>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import AttendanceMark from '@/components/servicebook/atoms/AttendanceMark.vue'
import ReportCard from '@/components/servicebook/molecules/ReportCard.vue'
import type { AttendanceReport, AttendanceReportPerson } from '@/types/servicebook'
import {
  ENTRY_LABELS,
  entryState,
  matrixDepartments,
  serviceDay,
  serviceTopic,
  type EntryState,
  type ReportGroupKey,
  type ReportPeople,
} from '@/utils/attendanceReport'
import { formatMonth } from '@/utils/reportPeriod'

const props = defineProps<{
  report: AttendanceReport
  people: ReportPeople
  labels: Record<ReportGroupKey, string>
  departments: { id: number; name: string }[]
}>()
const emit = defineEmits<{ select: [person: AttendanceReportPerson] }>()

const STATES: EntryState[] = ['A', 'E', 'F']
const detail = ref('')
const items = computed(() => props.report.services.items)
const matrices = computed(() => matrixDepartments(props.report, props.people))
/** Columns that begin a new month within their department. */
const monthStarts = computed(() => new Set(matrices.value.flatMap(({ columns }) =>
  columns.filter((column, position) => position > 0
    && items.value[column]!.start.slice(0, 7) !== items.value[columns[position - 1]!]!.start.slice(0, 7)))))

function departmentName(id: number | null): string {
  return props.departments.find((department) => department.id === id)?.name ?? 'Ohne Abteilung'
}

function show(event: MouseEvent) {
  const cell = (event.target as HTMLElement).closest<HTMLElement>('td[data-person]')
  if (!cell) return
  const [key, id] = cell.dataset.person!.split(':') as [ReportGroupKey, string]
  const column = Number(cell.dataset.column)
  const person = props.report[key].people.find((entry) => entry.id === Number(id))
  const service = items.value[column]
  if (!person || !service) return
  const state = entryState(person, column)
  const where = service.place ? `, ${service.place}` : ''
  detail.value = `${person.full_name}, ${serviceDay(service)}: ${state ? ENTRY_LABELS[state] : 'kein Eintrag'}. ${serviceTopic(service)}${where}`
}
</script>

<style scoped>
.matrix { display: flex; flex-direction: column; gap: var(--jf-space-2); }
.matrix__detail { position: sticky; top: var(--jf-space-1); z-index: 4; margin: 0; padding: var(--jf-space-1) var(--jf-space-1-5); border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-md); background: var(--jf-color-card); font-size: var(--jf-text-sm); }
.matrix__legend { display: flex; flex-wrap: wrap; gap: var(--jf-space-0-5) var(--jf-space-2); margin: 0; padding: 0; list-style: none; font-size: var(--jf-text-sm); color: var(--jf-color-text-muted); }
.matrix__legend li { display: inline-flex; align-items: center; gap: var(--jf-space-0-5); }
/* relative: hidden texts of the marks scroll along instead of widening the page. */
.matrix__scroll { position: relative; max-height: 72vh; overflow: auto; }
.matrix__scroll:focus-visible { outline: var(--jf-focus-ring); }
table { border-collapse: separate; border-spacing: 0; font-size: var(--jf-text-sm); }
th, td { height: 2.25rem; min-width: 2.25rem; padding: 0; border-bottom: 1px solid var(--jf-color-border); text-align: center; }
td :deep(.mark) { vertical-align: middle; }
.is-month { border-left: 1px solid var(--jf-color-text-muted); }
thead th { position: sticky; top: 0; z-index: 2; padding-bottom: var(--jf-space-0-5); background: var(--jf-color-card); vertical-align: bottom; }
.matrix__name { position: sticky; left: 0; z-index: 1; width: 11rem; min-width: 11rem; max-width: 11rem; padding-right: var(--jf-space-1); background: var(--jf-color-card); text-align: left; overflow: hidden; text-overflow: ellipsis; }
thead .matrix__name { z-index: 3; }
.matrix__name button { width: 100%; min-height: 2.25rem; padding: 0; border: 0; background: none; color: var(--jf-color-text); font: inherit; font-weight: var(--jf-weight-medium); text-align: left; cursor: pointer; }
.matrix__name button:hover { text-decoration: underline; }
.matrix__name button:focus-visible { outline: var(--jf-focus-ring); outline-offset: -2px; }
.matrix__topic { display: block; height: 9.5rem; margin: 0 auto var(--jf-space-0-5); writing-mode: vertical-rl; transform: rotate(180deg); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; font-weight: var(--jf-weight-medium); color: var(--jf-color-text-muted); text-align: left; line-height: 2.25rem; }
.matrix__day, .matrix__month { display: block; line-height: 1.2; }
.matrix__month { font-size: 0.625rem; font-weight: var(--jf-weight-medium); color: var(--jf-color-text-muted); white-space: nowrap; }
.matrix__part th { color: var(--jf-color-primary); vertical-align: bottom; }
.matrix__sum { font-weight: var(--jf-weight-bold); }
.matrix__sum > * { border-top: 1px solid var(--jf-color-text-muted); }
@media (max-width: 640px) {
  .matrix__name { width: 7.5rem; min-width: 7.5rem; max-width: 7.5rem; font-size: var(--jf-text-xs); }
  .matrix__name button { min-height: var(--jf-touch-target); }
}
</style>

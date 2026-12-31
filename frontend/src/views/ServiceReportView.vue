<template>
  <AppPage class="service-report">
    <OverviewHeader
      title="Anwesenheitsauswertung"
      subtitle="Wer war wann und wo dabei? Als Übersicht, PDF oder Excel-Datei."
      :back-to="{ name: 'servicebook' }"
      back-label="Dienstbuch"
    >
      <template v-if="hasEntries" #actions>
        <Button v-if="mayExport" label="Excel" icon="pi pi-file-excel" severity="secondary" outlined :loading="store.exporting" @click="store.exportExcel()" />
        <Button v-if="slidesDepartments.length" label="Folien (PowerPoint)" icon="pi pi-desktop" severity="secondary" outlined @click="slidesOpen = true" />
        <Button label="PDF erstellen" icon="pi pi-file-pdf" @click="pdfOpen = true" />
      </template>
    </OverviewHeader>

    <ReportFilters v-model="filters" :groups="store.report?.groups ?? []" :labels="labels" />
    <p v-if="!period" role="alert" class="report-error">Wähle ein gültiges Anfangs- und Enddatum. Der Beginn muss vor dem Ende liegen.</p>
    <p v-if="store.exportError" role="alert" class="report-error"><i class="pi pi-exclamation-triangle" aria-hidden="true"></i> {{ store.exportError }}</p>

    <StateView v-if="store.loading && !store.report" kind="loading" />
    <StateView
      v-else-if="errorState"
      :kind="errorState"
      :title="errorState === 'forbidden' ? 'Keine Berechtigung' : 'Auswertung konnte nicht geladen werden'"
      :message="errorState === 'forbidden' ? 'Für die Auswertung brauchst du das Recht, Anwesenheiten zu sehen.' : store.error ?? undefined"
      @retry="load"
    />
    <StateView
      v-else-if="store.report && !hasEntries"
      kind="empty"
      title="Keine Einträge im Zeitraum"
      message="Für diese Auswahl wurde noch keine Anwesenheit erfasst. Wähle einen anderen Zeitraum oder eine andere Gruppe."
    />

    <template v-else-if="store.report">
      <div class="tabs" role="tablist" aria-label="Ansichten der Auswertung" @keydown="onTabKey">
        <button
          v-for="entry in TABS"
          :id="`report-tab-${entry.id}`"
          :key="entry.id"
          type="button"
          role="tab"
          :aria-selected="tab === entry.id"
          aria-controls="report-panel"
          :tabindex="tab === entry.id ? 0 : -1"
          @click="tab = entry.id"
        >{{ entry.label }}</button>
      </div>

      <div id="report-panel" role="tabpanel" class="panel" :aria-labelledby="`report-tab-${tab}`" :aria-busy="store.loading || undefined">
        <ReportOverview
          v-if="tab === 'overview'"
          :report="store.report"
          :previous="store.previous"
          :people="filters.people"
          :labels="labels"
          @warnings="showWarnings"
        />

        <template v-else-if="tab === 'people'">
          <div class="people-controls">
            <SegmentedControl v-model="show" label="Anzeigen" :options="showOptions" />
            <label>Sortieren
              <select v-model="sort">
                <option value="name">Name</option>
                <option value="high">Höchste Quote zuerst</option>
                <option value="low">Niedrigste Quote zuerst</option>
              </select>
            </label>
          </div>
          <ReportPeopleList
            v-for="key in shownGroups"
            :key="key"
            :title="labels[key]"
            :group="store.report[key]"
            :previous="comparable(store.previous, key)"
            :sort="sort"
            :only-warnings="show === 'warnings'"
            @select="selected = $event"
          />
          <p class="report-note">
            Hinweise: geringe Teilnahme unter {{ store.report.thresholds.low_rate }} % ab {{ store.report.thresholds.low_rate_min_records }} Einträgen;
            Rückgang um mindestens {{ store.report.thresholds.decline_points }} Prozentpunkte von der früheren zur späteren Hälfte der eigenen Einträge;
            mindestens {{ store.report.thresholds.missed_in_a_row }}-mal in Folge nicht anwesend (entschuldigt zählt mit).
            Stunden zählen nur bei Anwesenheit.
          </p>
        </template>

        <ReportMatrix
          v-else-if="tab === 'matrix'"
          :report="store.report"
          :people="filters.people"
          :labels="labels"
          :departments="departmentsStore.departments"
          @select="selected = $event"
        />
        <ReportServicesList v-else :report="store.report" :people="filters.people" :labels="labels" />
      </div>
    </template>

    <ReportPersonSheet v-if="store.report && selected" :report="store.report" :person="selected" @close="selected = null" />
    <ReportPdfSheet v-if="store.report && pdfOpen" :people="filters.people" @close="pdfOpen = false" />
    <ReportSlidesSheet
      v-if="slidesOpen"
      :departments="slidesDepartments"
      :active-department="departmentsStore.activeDepartmentId"
      :period="period"
      @close="slidesOpen = false"
    />
  </AppPage>
</template>

<script setup lang="ts">
import { computed, nextTick, onMounted, onUnmounted, ref, watch } from 'vue'
import Button from 'primevue/button'
import AppPage from '@/components/layout/AppPage.vue'
import OverviewHeader from '@/components/layout/OverviewHeader.vue'
import SegmentedControl, { type SegmentedOption } from '@/components/common/SegmentedControl.vue'
import StateView, { stateForError } from '@/components/common/StateView.vue'
import ReportFilters, { type ReportFilterState } from '@/components/servicebook/organisms/ReportFilters.vue'
import ReportMatrix from '@/components/servicebook/organisms/ReportMatrix.vue'
import ReportOverview from '@/components/servicebook/organisms/ReportOverview.vue'
import ReportPdfSheet from '@/components/servicebook/organisms/ReportPdfSheet.vue'
import ReportPeopleList, { type PeopleSort } from '@/components/servicebook/organisms/ReportPeopleList.vue'
import ReportPersonSheet from '@/components/servicebook/organisms/ReportPersonSheet.vue'
import ReportServicesList from '@/components/servicebook/organisms/ReportServicesList.vue'
import ReportSlidesSheet from '@/components/servicebook/organisms/ReportSlidesSheet.vue'
import { useClientConfiguration } from '@/composables/useClientConfiguration'
import { useQueryTableState } from '@/composables/useQueryTableState'
import { useAttendanceReportStore } from '@/stores/attendanceReport'
import { useAuthStore } from '@/stores/auth'
import { useDepartmentsStore } from '@/stores/departments'
import type { AttendanceReportParams, AttendanceReportPerson } from '@/types/servicebook'
import { comparable, reportParts, type ReportGroupKey, type ReportPeople } from '@/utils/attendanceReport'
import { canExport, hasPermInDepartment } from '@/utils/exportPermission'
import { isIsoDate, isReportRange, reportPeriod, type ReportPeriod } from '@/utils/reportPeriod'

type Tab = 'overview' | 'people' | 'matrix' | 'services'
type Show = 'all' | 'warnings'

const TABS: { id: Tab; label: string }[] = [
  { id: 'overview', label: 'Überblick' },
  { id: 'people', label: 'Personen' },
  { id: 'matrix', label: 'Wer war wann da' },
  { id: 'services', label: 'Dienste' },
]
const URL_DEFAULTS = { tab: 'overview', range: '12m', people: 'both', show: 'all', sort: 'name' }

const store = useAttendanceReportStore()
const auth = useAuthStore()
const departmentsStore = useDepartmentsStore()
const { configuration } = useClientConfiguration()
const { getString, getInt, syncToUrl } = useQueryTableState()

/** The value from the address if it is one of the known ones, otherwise the default. */
function fromUrl<T extends string>(key: keyof typeof URL_DEFAULTS, known: readonly T[]): T {
  const value = getString(key) as T
  return known.includes(value) ? value : (URL_DEFAULTS[key] as T)
}

function initialFilters(): ReportFilterState {
  const range = getString('range')
  const defaults = reportPeriod('year')
  const [from, to] = [getString('from'), getString('to')]
  return {
    range: isReportRange(range) ? range : '12m',
    from: isIsoDate(from) ? from : defaults.date_from,
    to: isIsoDate(to) ? to : defaults.date_to,
    people: fromUrl<ReportPeople>('people', ['both', 'members', 'staff']),
    group: getInt('group', 0) || null,
    compare: getString('compare') !== 'no',
  }
}

const filters = ref<ReportFilterState>(initialFilters())
const tab = ref<Tab>(fromUrl('tab', TABS.map((entry) => entry.id)))
const show = ref<Show>(fromUrl('show', ['all', 'warnings']))
const sort = ref<PeopleSort>(fromUrl('sort', ['name', 'high', 'low']))
const selected = ref<AttendanceReportPerson | null>(null)
const pdfOpen = ref(false)
const slidesOpen = ref(false)

const labels = computed<Record<ReportGroupKey, string>>(() => ({
  members: configuration.member_label,
  staff: configuration.staff_label,
}))
const mayExport = computed(() => canExport(auth.user, 'export_member', departmentsStore.activeDepartmentId))
/** Where the person may see the annual report, within the selected department if there is one. */
const slidesDepartments = computed(() => {
  if (!configuration.annual_report_enabled) return []
  const { activeDepartmentId, departments } = departmentsStore
  return departments.filter(({ id }) =>
    (activeDepartmentId === null || id === activeDepartmentId) && hasPermInDepartment(auth.user, 'membership.view_annualreport', id))
})
const errorState = computed(() => (store.errorKind ? stateForError(store.errorKind) : null))

/** Nothing while a custom period is incomplete or the wrong way round. */
const period = computed<ReportPeriod | null>(() => {
  const { range, from, to } = filters.value
  if (range !== 'custom') return reportPeriod(range)
  return isIsoDate(from) && isIsoDate(to) && from <= to ? { date_from: from, date_to: to } : null
})
const params = computed<AttendanceReportParams | null>(() => {
  if (!period.value) return null
  const { group, people } = filters.value
  return { ...period.value, ...(group && people !== 'staff' ? { group } : {}) }
})

const shownGroups = computed<ReportGroupKey[]>(() => {
  const { main, second } = reportParts(filters.value.people)
  return second && store.report?.[second].people.length ? [main, second] : [main]
})
const hasEntries = computed(() => shownGroups.value.some((key) => store.report?.[key].summary.recorded))
const showOptions = computed<SegmentedOption<Show>[]>(() => {
  const sum = (field: 'people' | 'with_warnings') =>
    shownGroups.value.reduce((total, key) => total + (store.report?.[key].summary[field] ?? 0), 0)
  return [
    { value: 'all', label: 'Alle', count: sum('people') },
    { value: 'warnings', label: 'Mit Hinweis', count: sum('with_warnings') },
  ]
})

function load() {
  if (params.value) void store.load(params.value, filters.value.compare)
}

function showWarnings() {
  show.value = 'warnings'
  tab.value = 'people'
}

function onTabKey(event: KeyboardEvent) {
  const step = { ArrowRight: 1, ArrowLeft: -1 }[event.key]
  if (!step) return
  event.preventDefault()
  const index = TABS.findIndex((entry) => entry.id === tab.value)
  tab.value = TABS[(index + step + TABS.length) % TABS.length]!.id
  void nextTick(() => document.getElementById(`report-tab-${tab.value}`)?.focus())
}

// Only what changes the numbers asks the server again.
watch(() => JSON.stringify([params.value, filters.value.compare]), load)
watch([filters, tab, show, sort], () => {
  const { range, from, to, people, group, compare } = filters.value
  const custom = range === 'custom'
  syncToUrl({
    tab: tab.value, range, from: custom ? from : null, to: custom ? to : null, people, group,
    compare: compare ? null : 'no', show: show.value, sort: sort.value,
  }, URL_DEFAULTS)
})

store.reset()
onMounted(load)
// Personal data does not stay behind in memory once the page is left.
onUnmounted(() => store.reset())
</script>

<style scoped>
.tabs { display: flex; gap: var(--jf-space-0-5); overflow-x: auto; border-bottom: 1px solid var(--jf-color-border); }
.tabs button { flex: none; min-height: var(--jf-touch-target); padding: 0 var(--jf-space-1-5); border: 0; border-bottom: 3px solid transparent; background: none; color: var(--jf-color-text-muted); font: inherit; font-weight: var(--jf-weight-semibold); white-space: nowrap; cursor: pointer; }
.tabs [aria-selected='true'] { border-color: var(--jf-color-primary); color: var(--jf-color-primary); }
.tabs button:focus-visible { outline: var(--jf-focus-ring); outline-offset: -2px; }
.panel { display: flex; flex-direction: column; gap: var(--jf-space-2); min-width: 0; }
.panel[aria-busy] { opacity: 0.6; }
.people-controls { display: flex; flex-wrap: wrap; align-items: flex-end; justify-content: space-between; gap: var(--jf-space-1-5); }
.people-controls label { display: flex; flex-direction: column; gap: var(--jf-space-0-5); font-size: var(--jf-text-sm); color: var(--jf-color-text-muted); }
.people-controls select { min-height: var(--jf-touch-target); padding: 0 var(--jf-space-1); border: 1px solid var(--p-form-field-border-color); border-radius: var(--jf-radius-md); background: var(--p-form-field-background); color: var(--jf-color-text); font: inherit; font-size: 1rem; }
.people-controls select:focus-visible { outline: var(--jf-focus-ring); outline-offset: 1px; }
.report-note { margin: 0; font-size: var(--jf-text-xs); color: var(--jf-color-text-muted); }
.report-error { margin: 0; color: var(--jf-color-danger); }
</style>

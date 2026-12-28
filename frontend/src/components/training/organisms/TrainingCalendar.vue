<template>
  <div class="training-calendar">
    <!-- Toolbar: period on the left, view switch and actions on the right -->
    <div class="cal-toolbar">
      <MonthSwitcher v-if="!showListView" v-model:year="currentYear" v-model:month="currentMonth" />
      <h2 v-else class="cal-title">Alle Übungen</h2>

      <div class="cal-actions">
        <SegmentedControl
          :model-value="showListView ? 'list' : 'calendar'"
          :options="viewOptions"
          label="Ansicht"
          @update:model-value="setView"
        />
        <Button icon="pi pi-book" label="Bibliothek" text severity="secondary" @click="router.push('/training/library')" />
        <Button v-if="canCreate" icon="pi pi-bookmark" label="Vorlagen" severity="secondary" outlined @click="openTemplates(null)" />
        <Button v-if="canCreate" icon="pi pi-plus" label="Übung erstellen" @click="openCreate" />
      </div>
    </div>

    <StateView v-if="trainingStore.error" kind="error" :message="trainingStore.error" @retry="loadSessions" />

    <!-- List view -->
    <div v-if="showListView" class="session-list-view">
      <div class="list-search-bar">
        <InputText v-model="listSearch" placeholder="Übungen suchen…" aria-label="Übungen suchen" class="list-search-input" />
      </div>
      <StateView v-if="loading" kind="loading" title="Übungen werden geladen …" />
      <StateView v-else-if="!filteredListSessions.length" kind="empty" title="Keine Übungen gefunden." />
      <div v-else class="session-list-items">
        <div
          v-for="session in filteredListSessions"
          :key="session.occurrence_key"
          class="list-session-item"
          @click="openSession(session)"
        >
          <div class="list-item-date">
            <span class="list-date-day">{{ formatShortDate(session.occurrence_date) }}</span>
            <span class="list-date-time">{{ formatTime(session.start_time) }}</span>
          </div>
          <div class="list-item-info">
            <strong class="session-title-with-icon">
              <i v-if="session.is_recurring" class="pi pi-sync recurrence-icon" title="Terminserie" />
              {{ session.title }} <TrainingStatusBadge :status="session.status" /> <RestrictedBadge v-if="session.restricted" />
            </strong>
            <span v-if="departmentMeta(session.id).label" class="dept-chip" :style="departmentChipStyle(session.id)">
              {{ departmentMeta(session.id).label }}
            </span>
            <span v-if="newCount(session)" class="news-chip"><i class="pi pi-inbox" aria-hidden="true" />{{ newCount(session) }} neu</span>
            <span v-if="session.location" class="session-location">{{ session.location }}</span>
            <AttendanceLink v-if="participationStore.attendance[session.id]" :session-id="session.id" :title="session.title" :counts="participationStore.attendance[session.id]!" @click.stop />
          </div>
          <div class="list-item-actions">
            <Button v-if="session.can_manage_plan" icon="pi pi-trash" text severity="danger" :aria-label="`${session.title} löschen`" @click.stop="confirmDeleteSession(session)" />
            <Button icon="pi pi-arrow-right" text :aria-label="`${session.title} öffnen`" @click.stop="openSession(session)" />
          </div>
        </div>
      </div>
    </div>

    <!-- Calendar grid -->
    <MonthGrid
      v-if="!showListView && !loading"
      :year="currentYear"
      :month="currentMonth"
      :entries="sessionsByDay"
      :entry-key="(session) => session.occurrence_key"
      :label="`Übungen im ${monthLabel(currentYear, currentMonth)}`"
      :noun="['Übung', 'Übungen']"
      empty-label="keine Übung"
      @open-day="openDayDetail"
    >
      <template #entry="{ entry: session }">
        <MonthEntry
          :title="session.title"
          :label="sessionLabel(session)"
          :icon="trainingStatusMeta(session.status).icon"
          :tone="session.status ?? 'draft'"
          :time="formatTime(session.start_time)"
          :detail="session.location"
          :accent="departmentMeta(session.id).color ?? undefined"
          :restricted="session.restricted"
          :recurring="session.is_recurring"
          :news="newCount(session)"
          @click.stop="openSession(session)"
        />
      </template>
    </MonthGrid>

    <StateView v-else-if="!showListView" kind="loading" title="Kalender wird geladen …" />

    <!-- Create session dialog -->
    <AppDialog
      v-model:visible="showCreate"
      header="Übung erstellen"
      :style="{ width: '640px' }"
    >
      <TrainingSessionForm :initial-data="prefillDate ? { date: prefillDate } as any : null" @success="onSessionCreated" @cancel="showCreate = false" />
    </AppDialog>

    <TrainingTemplatesDialog v-model:visible="showTemplates" :default-date="templateDate" :department="departmentsStore.activeDepartmentId" @created="(created) => router.push(`/training/sessions/${created.id}/plan`)" />
    <SeriesDialog v-model:visible="showSeries" :session-id="seriesSessionId" @changed="loadSessions" />

    <!-- Day detail panel -->
    <AppDialog
      kind="short"
      v-model:visible="showDayDetail"
      :header="dayDetailTitle"
      :style="{ width: '500px' }"
    >
      <div class="day-sessions">
        <p v-if="!selectedDaySessions.length" class="day-empty">An diesem Tag ist noch keine Übung geplant.</p>
        <div
          v-for="session in selectedDaySessions"
          :key="session.occurrence_key"
          class="day-session-item"
          @click="openSession(session)"
        >
          <div class="session-time">{{ formatTime(session.start_time) }}</div>
          <div class="session-info">
            <strong class="session-title-with-icon">
              <i v-if="session.is_recurring" class="pi pi-sync recurrence-icon" title="Terminserie" />
              {{ session.title }} <TrainingStatusBadge :status="session.status" /> <RestrictedBadge v-if="session.restricted" />
            </strong>
            <span v-if="departmentMeta(session.id).label" class="dept-chip" :style="departmentChipStyle(session.id)">
              {{ departmentMeta(session.id).label }}
            </span>
            <span v-if="newCount(session)" class="news-chip"><i class="pi pi-inbox" aria-hidden="true" />{{ newCount(session) }} neu</span>
            <span v-if="session.location" class="session-location">{{ session.location }}</span>
            <AttendanceLink v-if="participationStore.attendance[session.id]" :session-id="session.id" :title="session.title" :counts="participationStore.attendance[session.id]!" @click.stop />
          </div>
          <div class="session-actions">
            <Button icon="pi pi-calendar" text title="Planer" :aria-label="`${session.title} im Planer öffnen`" @click.stop="goToPlanner(session.id)" />
            <Button v-if="session.can_manage_plan" icon="pi pi-trash" text severity="danger" title="Löschen" :aria-label="`${session.title} löschen`" @click.stop="confirmDeleteSession(session)" />
          </div>
        </div>
      </div>
      <template #footer>
        <Button v-if="canCreate" label="Aus Vorlage" icon="pi pi-bookmark" severity="secondary" outlined @click="openTemplates(selectedCell?.iso ?? null)" />
        <Button v-if="canCreate" label="Übung erstellen" icon="pi pi-plus" @click="openCreateForDay" />
      </template>
    </AppDialog>
  </div>
</template>

<script setup lang="ts">
import TrainingStatusBadge from '../atoms/TrainingStatusBadge.vue'
import { ref, computed, onMounted, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useConfirm } from 'primevue/useconfirm'
import Button from 'primevue/button'
import AppDialog from '@/components/common/AppDialog.vue'
import InputText from 'primevue/inputtext'
import AttendanceLink from '@/components/participation/AttendanceLink.vue'
import RestrictedBadge from '@/components/common/RestrictedBadge.vue'
import SegmentedControl, { type SegmentedOption } from '@/components/common/SegmentedControl.vue'
import StateView from '@/components/common/StateView.vue'
import MonthEntry from '@/components/common/calendar/MonthEntry.vue'
import MonthGrid from '@/components/common/calendar/MonthGrid.vue'
import MonthSwitcher from '@/components/common/calendar/MonthSwitcher.vue'
import { RESTRICTED_LABEL } from '@/utils/duties'
import TrainingSessionForm from '../molecules/TrainingSessionForm.vue'
import SeriesDialog from '../molecules/SeriesDialog.vue'
import TrainingTemplatesDialog from './TrainingTemplatesDialog.vue'
import { useTrainingStore } from '@/stores/training'
import { useParticipationStore } from '@/stores/participation'
import { useAuthStore } from '@/stores/auth'
import { useDepartmentsStore } from '@/stores/departments'
import {
  calendarSessionsForRange,
  type TrainingCalendarSession,
} from '../utils/recurrence'
import { calendarRequest } from '../utils/calendarRequest'
import { savesData, whenIdle } from '@/utils/idle'
import { toIsoDateLocal } from '@/utils/dateParsing'
import { trainingStatusMeta } from '../utils/trainingStatus'
import { monthLabel, type MonthCell } from '@/utils/calendarLayout'

const router = useRouter()
const route = useRoute()
const confirm = useConfirm()
const trainingStore = useTrainingStore()
const participationStore = useParticipationStore()
// NOTIF-02.3: new responses since the registrations were last opened (only upcoming services).
const newCount = (session: TrainingCalendarSession) => participationStore.newResponses[session.id] ?? 0
const departmentsStore = useDepartmentsStore()
const auth = useAuthStore()
const canCreate = computed(() => auth.hasPerm('training.can_manage_training'))

const today = new Date()
// `?month=YYYY-MM` (e.g. from the planner's back link) selects the initial month.
const requested = /^(\d{4})-(0[1-9]|1[0-2])$/.exec(String(route.query.month ?? ''))
const currentYear = ref(requested ? Number(requested[1]) : today.getFullYear())
const currentMonth = ref(requested ? Number(requested[2]) - 1 : today.getMonth()) // 0-based

const showCreate = ref(false)
const showDayDetail = ref(false)
const showSeries = ref(false)
const seriesSessionId = ref<number | null>(null)
const showTemplates = ref(false)
const templateDate = ref<string | null>(null)

function openTemplates(date: string | null) {
  templateDate.value = date
  showDayDetail.value = false
  showTemplates.value = true
}
const prefillDate = ref<string | null>(null)
const selectedCell = ref<MonthCell | null>(null)

// List view state
type CalendarView = 'calendar' | 'list'
const viewOptions: SegmentedOption<CalendarView>[] = [
  { value: 'calendar', label: 'Kalender' },
  { value: 'list', label: 'Liste' },
]
const showListView = ref(false)
const listSearch = ref('')

const filteredListSessions = computed(() => {
  const q = listSearch.value.toLowerCase().trim()
  if (!q) return displaySessions.value
  return displaySessions.value.filter(
    (s) => s.title.toLowerCase().includes(q) || s.location?.toLowerCase().includes(q),
  )
})

async function toggleListView() {
  showListView.value = !showListView.value
  if (showListView.value) {
    // Load all upcoming sessions for list mode
    try { await trainingStore.fetchSessions({ limit: 500 }) } catch { /* visible store error */ return }
    void loadAnswers()
  }
}

function setView(view: CalendarView) {
  if ((view === 'list') !== showListView.value) toggleListView()
}

function formatShortDate(dateStr: string) {
  return new Date(dateStr).toLocaleDateString('de-DE', {
    weekday: 'short', day: 'numeric', month: 'short',
  })
}

function formatTime(time: string | null | undefined): string {
  return time ? time.slice(0, 5) : ''
}

const loading = computed(() => trainingStore.loading)
const sessions = computed(() => trainingStore.sessions)

const visibleDateRange = computed(() => {
  const { date_from, date_to } = calendarRequest(currentYear.value, currentMonth.value)
  return { fromIso: date_from, toIso: date_to }
})

const displaySessions = computed(() =>
  calendarSessionsForRange(
    sessions.value,
    visibleDateRange.value.fromIso,
    visibleDateRange.value.toIso,
  ),
)

const dayDetailTitle = computed(() => {
  if (!selectedCell.value) return ''
  return selectedCell.value.date.toLocaleDateString('de-DE', { weekday: 'long', day: 'numeric', month: 'long' })
})

const sessionsByDay = computed(() => {
  const byDay: Record<string, TrainingCalendarSession[]> = {}
  for (const session of displaySessions.value) (byDay[session.occurrence_date] ??= []).push(session)
  return byDay
})

const selectedDaySessions = computed(() => (selectedCell.value ? sessionsByDay.value[selectedCell.value.iso] ?? [] : []))

function sessionLabel(session: TrainingCalendarSession): string {
  return [
    formatTime(session.start_time),
    session.title,
    trainingStatusMeta(session.status).label,
    session.restricted ? RESTRICTED_LABEL : '',
    session.is_recurring ? 'Terminserie' : '',
    newCount(session) ? `${newCount(session)} neue Rückmeldung${newCount(session) === 1 ? '' : 'en'}` : '',
    departmentMeta(session.id).label ?? '',
    session.location ?? '',
  ].filter(Boolean).join(' · ')
}

async function loadSessions() {
  const [year, month] = [currentYear.value, currentMonth.value]
  try { await trainingStore.fetchSessions(calendarRequest(year, month)) } catch { /* visible store error, retry button */ return }
  // Turning the page is the most likely next step; other months follow from there.
  whenIdle(() => {
    if (savesData() || year !== currentYear.value || month !== currentMonth.value) return
    for (const step of [1, -1]) void trainingStore.prefetchSessions(calendarRequest(year, month + step))
  })
  await loadAnswers()
}

/** New answers and expected people, only for upcoming services that others can see. */
async function loadAnswers() {
  const today = toIsoDateLocal(new Date())
  const upcoming = trainingStore.sessions.filter((s) => s.date >= today && s.status !== 'draft').map((s) => s.id)
  const ids = [...new Set(upcoming)]
  await Promise.all([participationStore.loadNewResponses(ids), participationStore.loadAttendance(ids)])
}

function openCreate() {
  if (!canCreate.value) return
  prefillDate.value = null
  showCreate.value = true
}

function openCreateForDay() {
  if (!canCreate.value) return
  if (selectedCell.value) prefillDate.value = selectedCell.value.iso
  showDayDetail.value = false
  showCreate.value = true
}

function openDayDetail(cell: MonthCell) {
  selectedCell.value = cell
  showDayDetail.value = true
}

function openSession(session: TrainingCalendarSession) {
  router.push(`/training/sessions/${session.id}/plan`)
}

function hasFutureLinkedService(session: TrainingCalendarSession): boolean {
  if (session.requires_service_confirmation || !session.linked_service_id || !session.linked_service_start) {
    return false
  }
  return new Date(session.linked_service_start) >= new Date()
}

async function runDeleteSession(
  session: TrainingCalendarSession,
  deleteLinkedService: boolean,
) {
  await trainingStore.deleteSession(session.id, { deleteLinkedService })
  await loadSessions()
}

function confirmDeleteSession(session: TrainingCalendarSession) {
  if (!session.can_manage_plan) return
  if (hasFutureLinkedService(session)) {
    confirm.require({
      header: 'Verknüpften Dienst löschen?',
      message:
        'Dieser zukünftige Termin ist mit einem Dienstbuch-Eintrag verknüpft. Mit "Mit Dienstbuch löschen" werden beide Einträge gelöscht. Mit "Nur Übung löschen" bleibt der Dienstbuch-Eintrag erhalten und wird nur entkoppelt.',
      icon: 'pi pi-exclamation-triangle',
      acceptLabel: 'Mit Dienstbuch löschen',
      rejectLabel: 'Nur Übung löschen',
      acceptClass: 'p-button-danger',
      accept: () => runDeleteSession(session, true),
      reject: () => runDeleteSession(session, false),
    })
    return
  }

  confirm.require({
    header: 'Übung löschen?',
    message: 'Soll diese Übung wirklich gelöscht werden?',
    icon: 'pi pi-exclamation-triangle',
    acceptLabel: 'Löschen',
    rejectLabel: 'Abbrechen',
    acceptClass: 'p-button-danger',
    accept: () => runDeleteSession(session, false),
  })
}

function goToPlanner(sessionId: number) {
  showDayDetail.value = false
  router.push(`/training/sessions/${sessionId}/plan`)
}

async function onSessionCreated(sessionId: number) {
  showCreate.value = false
  // A new recurring exercise only gets further dates through the explicit preview.
  const recurring = !!trainingStore.sessions.find((s) => s.id === sessionId)?.recurrence_rule
  await loadSessions()
  if (recurring) {
    seriesSessionId.value = sessionId
    showSeries.value = true
  }
}

/** Neutral accent for exercises whose department is not loaded. */
const FALLBACK_DEPARTMENT_COLOR = 'var(--p-surface-500)'

function departmentMeta(sessionId: number): { label: string | null; color: string | null } {
  const source = sessions.value.find((s) => s.id === sessionId)
  if (!source || source.department === null) {
    return { label: null, color: null }
  }

  const dept = departmentsStore.departments.find((d) => d.id === source.department)
  if (!dept) {
    return { label: 'Abteilung', color: FALLBACK_DEPARTMENT_COLOR }
  }

  return { label: dept.code || dept.name, color: dept.color || FALLBACK_DEPARTMENT_COLOR }
}

function departmentChipStyle(sessionId: number): Record<string, string> {
  const meta = departmentMeta(sessionId)
  return { '--dept-color': meta.color || FALLBACK_DEPARTMENT_COLOR }
}

watch([currentYear, currentMonth], loadSessions)
onMounted(loadSessions)

</script>

<style scoped>
.training-calendar {
  container: month-calendar / inline-size;
  display: flex;
  flex-direction: column;
  gap: var(--jf-space-2);
  min-width: 0;
}

/* Toolbar */
.cal-toolbar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: var(--jf-space-1-5) var(--jf-space-2);
}

.cal-title {
  margin: 0;
  min-width: 9.5rem;
  font-size: var(--jf-text-lg);
  font-weight: var(--jf-weight-bold);
  line-height: var(--jf-leading-tight);
  color: var(--jf-color-text);
  text-align: center;
  white-space: nowrap;
}

.cal-actions {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: flex-end;
  gap: var(--jf-space-1);
}

.cal-actions :deep(.p-button) {
  min-height: var(--jf-touch-target);
}

.news-chip {
  display: inline-flex;
  align-items: center;
  gap: var(--jf-space-0-5);
  font-size: var(--jf-text-sm);
  font-weight: var(--jf-weight-semibold);
  color: var(--jf-color-primary);
}

.list-session-item:focus-visible {
  outline: var(--jf-focus-ring);
  outline-offset: 1px;
}

@container month-calendar (max-width: 40rem) {
  .cal-toolbar { flex-direction: column; align-items: stretch; }
  .cal-actions { justify-content: flex-start; }
}

/* Desktops: the month fills the remaining screen height (see MonthGrid) */
@media (min-width: 1024px) {
  .training-calendar { flex: 1 1 auto; min-height: 0; }
}

/* Department chip */
.dept-chip {
  --dept-color: var(--p-surface-500);
  display: inline-flex;
  align-items: center;
  gap: var(--jf-space-0-5);
  width: fit-content;
  padding: 0 var(--jf-space-1);
  border: 1px solid color-mix(in srgb, var(--dept-color) 55%, transparent);
  border-radius: 999px;
  background: color-mix(in srgb, var(--dept-color) 12%, transparent);
  color: var(--jf-color-text);
  font-size: var(--jf-text-xs);
  font-weight: var(--jf-weight-semibold);
  line-height: 1.5;
}

.dept-chip::before {
  content: '';
  width: 0.5rem;
  height: 0.5rem;
  border-radius: 999px;
  background: var(--dept-color);
}

.session-title-with-icon {
  display: inline-flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--jf-space-0-5);
  color: var(--jf-color-text);
}

.recurrence-icon {
  font-size: var(--jf-text-xs);
  color: var(--jf-color-text-muted);
}

.session-location {
  color: var(--jf-color-text-muted);
  font-size: var(--jf-text-sm);
}

/* Day detail */
.day-sessions {
  display: flex;
  flex-direction: column;
  gap: var(--jf-space-1);
}

.day-empty {
  margin: 0;
  color: var(--jf-color-text-muted);
}

.day-session-item {
  display: flex;
  align-items: center;
  gap: var(--jf-space-1-5);
  padding: var(--jf-space-1) var(--jf-space-1-5);
  border: 1px solid var(--jf-color-border);
  border-radius: var(--jf-radius-md);
  cursor: pointer;
  transition: background-color var(--jf-duration);
}

.day-session-item:hover { background: var(--surface-hover); }

.session-time {
  min-width: 2.75rem;
  color: var(--jf-color-text-muted);
  font-size: var(--jf-text-sm);
  font-variant-numeric: tabular-nums;
}

.session-info {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: var(--jf-space-0-5);
}

.session-actions {
  display: flex;
  align-items: center;
}

/* List view */
.session-list-view { display: flex; flex-direction: column; gap: var(--jf-space-2); }
.list-search-bar { display: flex; }
.list-search-input { width: 100%; max-width: 26rem; }

.session-list-items {
  display: flex;
  flex-direction: column;
  border: 1px solid var(--jf-color-border);
  border-radius: var(--jf-radius-lg);
  background: var(--jf-color-card);
  box-shadow: var(--jf-shadow-sm);
  overflow: hidden;
}

.list-session-item {
  display: flex;
  align-items: center;
  gap: var(--jf-space-2);
  padding: var(--jf-space-1-5) var(--jf-space-2);
  cursor: pointer;
  transition: background-color var(--jf-duration);
}

.list-session-item + .list-session-item { border-top: 1px solid var(--jf-color-border); }
.list-session-item:hover { background: var(--surface-hover); }

.list-item-date {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 6.5rem;
}

.list-date-day { font-size: var(--jf-text-sm); font-weight: var(--jf-weight-semibold); color: var(--jf-color-text); }
.list-date-time { font-size: var(--jf-text-xs); color: var(--jf-color-text-muted); font-variant-numeric: tabular-nums; }
.list-item-info { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: var(--jf-space-0-5); }
.list-item-actions { display: flex; align-items: center; }

@container month-calendar (max-width: 34rem) {
  .list-session-item { flex-wrap: wrap; gap: var(--jf-space-1); padding: var(--jf-space-1-5); }
  .list-item-date { min-width: 0; flex-direction: row; gap: var(--jf-space-1); }
}
</style>

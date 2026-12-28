<template>
  <AppPage class="log-page">
    <OverviewHeader title="Protokoll" :subtitle="selectedType ? `Einträge: ${selectedType.name}` : 'Alle Einträge aus Mitgliedern und Listen'">
      <template #actions>
        <Button
          icon="pi pi-refresh"
          severity="secondary"
          text
          rounded
          aria-label="Aktualisieren"
          v-tooltip.top="'Aktualisieren'"
          :loading="loading"
          @click="loadEvents"
        />
        <Button label="Liste erstellen" icon="pi pi-list" @click="openCreateListDialog" />
      </template>
    </OverviewHeader>
  <div class="log-master-detail">
    <!-- Left sidebar: Event Type categories -->
    <div class="log-sidebar">
      <div class="log-sidebar-header">
        <span class="font-semibold text-lg">Kategorien</span>
      </div>
      <div class="log-sidebar-list">
        <!-- "All entries" entry -->
        <div
          class="log-sidebar-item"
          :class="{ 'log-sidebar-item--active': selectedTypeId === null }"
          @click="selectType(null)"
        >
          <span class="log-sidebar-item-name">Alle Einträge</span>
          <Badge v-if="totalAllCount > 0" :value="totalAllCount" severity="secondary" />
        </div>
        <!-- Individual event types -->
        <div
          v-for="eventType in eventTypes"
          :key="eventType.id"
          class="log-sidebar-item"
          :class="{ 'log-sidebar-item--active': selectedTypeId === eventType.id }"
          @click="selectType(eventType.id)"
        >
          <span class="log-sidebar-item-name">{{ eventType.name }}</span>
          <Badge v-if="eventType.event_count" :value="eventType.event_count" severity="secondary" />
        </div>
      </div>
    </div>

    <!-- Right panel: Events table -->
    <div class="log-content">
      <!-- Filters -->
      <div class="filters-row">
        <IconField class="search-input">
          <InputIcon class="pi pi-search" />
          <InputText
            v-model="search"
            placeholder="Suche nach Mitglied oder Notiz…"
            aria-label="Protokoll durchsuchen"
            class="w-full"
            @input="onSearchInput"
          />
        </IconField>
        <Select
          v-model="filterMember"
          :options="memberOptions"
          option-label="label"
          option-value="value"
          placeholder="Mitglied"
          show-clear
          filter
          class="filter-select"
          @change="onMemberFilterChange"
        />
      </div>

      <!-- Desktop Table -->
      <Card class="log-table-card">
        <template #content>
          <DataTable
            :value="events"
            :loading="loading"
            :rows="pageSize"
            :first="currentPage * pageSize"
            lazy
            :total-records="totalCount"
            paginator
            paginator-template="FirstPageLink PrevPageLink PageLinks NextPageLink LastPageLink RowsPerPageDropdown"
            :rows-per-page-options="[10, 25, 50]"
            current-page-report-template="{first} bis {last} von {totalRecords}"
            responsive-layout="scroll"
            striped-rows
            @page="onPage"
            @sort="onSort"
            class="log-table"
          >
            <template #empty>
              <div class="empty-state">
                <i class="pi pi-list"></i>
                <p>Keine Einträge gefunden</p>
              </div>
            </template>

            <Column field="datetime" header="Datum" sortable style="min-width: 140px">
              <template #body="{ data }">
                <span class="date-cell">
                  <i class="pi pi-calendar mr-1 text-color-secondary"></i>
                  {{ formatDate(data.datetime) }}
                </span>
              </template>
            </Column>

            <Column field="member_name" header="Mitglied" sortable style="min-width: 160px">
              <template #body="{ data }">
                <RouterLink
                  v-if="data.member"
                  :to="`/members/${data.member}`"
                  class="member-link"
                >
                  <i class="pi pi-user mr-1"></i>
                  {{ data.member_name }}
                </RouterLink>
                <span v-else>{{ data.member_name }}</span>
              </template>
            </Column>

            <Column v-if="selectedTypeId === null" field="event_type" header="Typ" style="min-width: 130px">
              <template #body="{ data }">
                <Tag
                  v-if="data.event_type"
                  :value="formatEventTypeLabel(data.event_type)"
                  severity="info"
                />
                <span v-else class="text-color-secondary">—</span>
              </template>
            </Column>

            <Column field="notes" header="Notizen" style="min-width: 250px">
              <template #body="{ data }">
                <div v-if="noteExcerpt(data)" class="notes-cell" :class="{ 'notes-cell--concealed': data.concealed }" v-tooltip.top="noteExcerpt(data)">
                  <i v-if="data.concealed" class="pi pi-lock" aria-hidden="true"></i> {{ noteExcerpt(data) }}
                </div>
                <span v-else class="text-color-secondary">—</span>
              </template>
            </Column>
          </DataTable>
        </template>
      </Card>

      <!-- Mobile Card List -->
      <div class="mobile-log-list">
        <div v-if="loading" class="flex justify-content-center p-4">
          <ProgressSpinner style="width: 2rem; height: 2rem" />
        </div>

        <div v-else-if="!events.length" class="empty-state">
          <i class="pi pi-list"></i>
          <p>Keine Einträge gefunden</p>
        </div>

        <template v-else>
          <Card v-for="event in events" :key="event.id" class="mobile-event-card mb-2">
            <template #content>
              <div class="mobile-event-header">
                <RouterLink
                  v-if="event.member"
                  :to="`/members/${event.member}`"
                  class="member-link font-semibold"
                >
                  {{ event.member_name }}
                </RouterLink>
                <span v-else class="font-semibold">{{ event.member_name }}</span>
                <Tag
                  v-if="event.event_type && selectedTypeId === null"
                  :value="formatEventTypeLabel(event.event_type)"
                  severity="info"
                  class="ml-auto"
                />
              </div>
              <div class="mobile-event-date text-color-secondary text-sm mt-1">
                <i class="pi pi-calendar mr-1"></i>
                {{ formatDate(event.datetime) }}
              </div>
              <div v-if="noteExcerpt(event)" class="mobile-event-notes mt-2" :class="{ 'notes-cell--concealed': event.concealed }">
                <i v-if="event.concealed" class="pi pi-lock" aria-hidden="true"></i> {{ noteExcerpt(event) }}
              </div>
            </template>
          </Card>

          <!-- Mobile Pagination -->
          <div class="mobile-pagination mt-3">
            <Button
              icon="pi pi-chevron-left"
              severity="secondary"
              text
              :disabled="currentPage === 0"
              @click="currentPage--; loadEvents()"
            />
            <span class="text-color-secondary text-sm">
              Seite {{ currentPage + 1 }} von {{ Math.ceil(totalCount / pageSize) || 1 }}
            </span>
            <Button
              icon="pi pi-chevron-right"
              severity="secondary"
              text
              :disabled="(currentPage + 1) * pageSize >= totalCount"
              @click="currentPage++; loadEvents()"
            />
          </div>
        </template>
      </div>
    </div>

    <!-- Create List Dialog -->
    <AppDialog
      v-model:visible="showCreateListDialog"
      header="Liste aus Protokollfilter erstellen"
      style="width: min(500px, 95vw)"
    >
      <div class="flex flex-column gap-4 pt-1">
        <div class="field">
          <label class="font-semibold block mb-2">Listenname *</label>
          <InputText
            v-model="newListName"
            class="w-full"
            placeholder="z.B. DSGVO-Unterschriften"
            autofocus
          />
        </div>

        <div class="field">
          <label class="font-semibold block mb-2">Datumsbereich (optional)</label>
          <div class="date-range">
            <DatePicker
              v-model="dateFrom"
              date-format="dd.mm.yy"
              placeholder="Von"
              fluid
              show-clear
              update-model-type="date"
            />
            <DatePicker
              v-model="dateTo"
              date-format="dd.mm.yy"
              placeholder="Bis"
              fluid
              show-clear
              update-model-type="date"
            />
          </div>
        </div>

        <div class="field">
          <div class="flex align-items-center gap-3">
            <ToggleSwitch v-model="invertSelection" input-id="invert-toggle" />
            <label for="invert-toggle" class="font-semibold cursor-pointer">Umgekehrte Auswahl</label>
          </div>
          <p class="text-sm text-color-secondary mt-2 mb-0">{{ invertDescription }}</p>
        </div>

        <div class="filter-summary surface-100 border-round p-3">
          <p class="text-sm m-0 text-color-secondary">
            <i class="pi pi-info-circle mr-1"></i>{{ filterSummary }}
          </p>
        </div>
      </div>

      <template #footer>
        <Button label="Abbrechen" text severity="secondary" @click="showCreateListDialog = false" />
        <Button
          label="Liste erstellen"
          icon="pi pi-check"
          :loading="creatingList"
          :disabled="!newListName.trim()"
          @click="submitCreateList"
        />
      </template>
    </AppDialog>

  </div>
  </AppPage>
</template>

<script setup lang="ts">
import { noteExcerpt } from '@/utils/noteText'
import AppPage from '@/components/layout/AppPage.vue'
import OverviewHeader from '@/components/layout/OverviewHeader.vue'
import IconField from 'primevue/iconfield'
import InputIcon from 'primevue/inputicon'
import { ref, computed, onMounted, watch } from 'vue'
import { cachedLoader } from '@/utils/responseCache'
import { RouterLink, useRouter } from 'vue-router'
import { useEventsStore } from '@/stores/events'
import { useMembersStore } from '@/stores/members'
import { useMemberListsStore } from '@/stores/lists'
import { useDepartmentsStore } from '@/stores/departments'
import { eventsApi } from '@/api/members'
import type { Event, EventType } from '@/types/events'
import { useQueryTableState } from '@/composables/useQueryTableState'
import { useToast } from 'primevue/usetoast'
import Badge from 'primevue/badge'
import Card from 'primevue/card'
import InputText from 'primevue/inputtext'
import Select from 'primevue/select'
import Button from 'primevue/button'
import AppDialog from '@/components/common/AppDialog.vue'
import DatePicker from 'primevue/datepicker'
import ToggleSwitch from 'primevue/toggleswitch'
import type { DataTablePageEvent, DataTableSortEvent } from 'primevue/datatable'
import DataTable from 'primevue/datatable'
import Column from 'primevue/column'
import Tag from 'primevue/tag'
import ProgressSpinner from 'primevue/progressspinner'
import { toIsoDateLocal } from '@/utils/dateParsing'
import { getApiErrorMessage } from '@/utils/apiError'

const eventsStore = useEventsStore()
const membersStore = useMembersStore()
const listsStore = useMemberListsStore()
const departmentsStore = useDepartmentsStore()
const router = useRouter()
const toast = useToast()
const { getInt, getString, syncToUrl } = useQueryTableState()

// ── Category selection ────────────────────────────────────────────────────
const selectedTypeId = ref<number | null>(null)
const eventTypes = computed(() => eventsStore.eventTypes)
const selectedType = computed<EventType | null>(() =>
  selectedTypeId.value !== null
    ? (eventTypes.value.find((t) => t.id === selectedTypeId.value) ?? null)
    : null,
)

// ── Events table ──────────────────────────────────────────────────────────
const events = ref<Event[]>([])
const loading = ref(false)
const totalCount = ref(0)
const totalAllCount = ref(0)
const pageSize = ref(getInt('rows', 25))
const currentPage = ref(getInt('page', 1) - 1)
const sortField = ref(getString('sortField', 'datetime'))
const sortOrder = ref<-1 | 1>((getInt('sortOrder', -1)) as -1 | 1)

const search = ref(getString('search'))
const filterMember = ref<number | null>(getInt('member', 0) || null)

const LOG_URL_DEFAULTS = { page: 1, rows: 25, sortField: 'datetime', sortOrder: -1 }
let searchTimeout: ReturnType<typeof setTimeout> | null = null

const memberOptions = computed(() =>
  membersStore.members.map((m) => ({ label: m.full_name, value: m.id })),
)

function formatDate(dateStr: string) {
  if (!dateStr) return '—'
  return new Date(dateStr).toLocaleDateString('de-DE', {
    day: '2-digit',
    month: '2-digit',
    year: 'numeric',
  })
}

function formatEventTypeLabel(eventType: EventType | null) {
  if (!eventType) return '—'
  return eventType.department === null ? `${eventType.name} (Global)` : eventType.name
}

function selectType(typeId: number | null) {
  selectedTypeId.value = typeId
  currentPage.value = 0
  syncToUrl(
    { search: search.value, member: filterMember.value, page: 1, rows: pageSize.value, sortField: sortField.value, sortOrder: sortOrder.value },
    LOG_URL_DEFAULTS,
  )
  loadEvents()
}

const fetchEvents = cachedLoader({
  name: 'log',
  request: (params: Parameters<typeof eventsApi.list>[0]) => eventsApi.list(params),
  apply: (data) => {
    events.value = data.results
    totalCount.value = data.count
  },
  loading,
})

function loadEvents() {
  const ordering = (sortOrder.value === -1 ? '-' : '') + sortField.value
  return fetchEvents({
    search: search.value || undefined,
    type: selectedTypeId.value ?? undefined,
    member: filterMember.value ?? undefined,
    ordering,
    limit: pageSize.value,
    offset: currentPage.value * pageSize.value,
  })
}

async function loadTotalAllCount() {
  try {
    const response = await eventsApi.list({ limit: 1, offset: 0 })
    totalAllCount.value = response.data.count
  } catch {
    // non-critical
  }
}

function onSearchInput() {
  if (searchTimeout) clearTimeout(searchTimeout)
  searchTimeout = setTimeout(() => {
    currentPage.value = 0
    syncToUrl(
      { search: search.value, member: filterMember.value, page: 1, rows: pageSize.value, sortField: sortField.value, sortOrder: sortOrder.value },
      LOG_URL_DEFAULTS,
    )
    loadEvents()
  }, 350)
}

function onPage(event: DataTablePageEvent) {
  currentPage.value = event.page
  pageSize.value = event.rows
  syncToUrl(
    { search: search.value, member: filterMember.value, page: event.page + 1, rows: event.rows, sortField: sortField.value, sortOrder: sortOrder.value },
    LOG_URL_DEFAULTS,
  )
  loadEvents()
}

function onSort(event: DataTableSortEvent) {
  sortField.value = (event.sortField as string) ?? 'datetime'
  sortOrder.value = (event.sortOrder as 1 | -1) ?? -1
  currentPage.value = 0
  syncToUrl(
    { search: search.value, member: filterMember.value, page: 1, rows: pageSize.value, sortField: sortField.value, sortOrder: sortOrder.value },
    LOG_URL_DEFAULTS,
  )
  loadEvents()
}

function onMemberFilterChange() {
  currentPage.value = 0
  syncToUrl(
    { search: search.value, member: filterMember.value, page: 1, rows: pageSize.value, sortField: sortField.value, sortOrder: sortOrder.value },
    LOG_URL_DEFAULTS,
  )
  loadEvents()
}

// ── Create List Dialog ────────────────────────────────────────────────────
const showCreateListDialog = ref(false)
const newListName = ref('')
const dateFrom = ref<Date | null>(null)
const dateTo = ref<Date | null>(null)
const invertSelection = ref(false)
const creatingList = ref(false)

const invertDescription = computed(() => {
  const typeName =
    selectedTypeId.value === null
      ? 'einem beliebigen Protokolleintrag'
      : (selectedType.value?.name ?? 'diesem Eintragstyp')
  const dateHint = dateFrom.value || dateTo.value ? ' (im gewählten Zeitraum)' : ''
  if (invertSelection.value) {
    return `Mitglieder, die KEINEN Eintrag vom Typ „${typeName}" haben${dateHint}.`
  }
  return `Mitglieder, die mindestens einen Eintrag vom Typ „${typeName}" haben${dateHint}.`
})

const filterSummary = computed(() => {
  const typeName =
    selectedTypeId.value === null ? 'Alle Eintragstypen' : (selectedType.value?.name ?? '')
  const parts = [`Kategorie: ${typeName}`]
  if (dateFrom.value) parts.push(`Von: ${dateFrom.value.toLocaleDateString('de-DE')}`)
  if (dateTo.value) parts.push(`Bis: ${dateTo.value.toLocaleDateString('de-DE')}`)
  if (invertSelection.value) parts.push('Auswahl umgekehrt')
  return parts.join(' · ')
})

function openCreateListDialog() {
  newListName.value = ''
  dateFrom.value = null
  dateTo.value = null
  invertSelection.value = false
  showCreateListDialog.value = true
}

async function submitCreateList() {
  if (!newListName.value.trim()) return
  creatingList.value = true
  try {
    const newList = await listsStore.createFromEventType({
      name: newListName.value.trim(),
      event_type_id: selectedTypeId.value,
      invert: invertSelection.value,
      date_from: dateFrom.value ? toIsoDateLocal(dateFrom.value) : null,
      date_to: dateTo.value ? toIsoDateLocal(dateTo.value) : null,
    })
    showCreateListDialog.value = false
    toast.add({
      severity: 'success',
      summary: 'Liste erstellt',
      detail: `„${newList.name}" wurde erstellt.`,
      life: 3000,
    })
    router.push({ name: 'list-detail', params: { id: newList.id } })
  } catch (err) {
    toast.add({
      severity: 'error',
      summary: 'Fehler',
      detail: getApiErrorMessage(err, 'Die Liste konnte nicht erstellt werden.'),
      life: 8000,
    })
  } finally {
    creatingList.value = false
  }
}

onMounted(() => {
  // The filters fill in on their own; the entries do not wait for them.
  void Promise.allSettled([eventsStore.fetchEventTypes(), membersStore.fetchMembers({ limit: 1000 })])
  loadEvents()
  loadTotalAllCount()
})

watch(() => departmentsStore.activeDepartmentId, async () => {
  eventsStore.invalidateEventTypesCache()
  await Promise.all([eventsStore.fetchEventTypes(), membersStore.fetchMembers({ limit: 1000 })])
  currentPage.value = 0
  loadEvents()
  loadTotalAllCount()
})
</script>

<style scoped>
/* ── Master-detail layout ─────────────────────────────────────────────── */
.log-master-detail {
  display: flex;
  align-items: flex-start;
  gap: var(--jf-space-3);
  min-height: 0;
}

/* ── Left sidebar ────────────────────────────────────────────────────── */
.log-sidebar {
  position: sticky;
  top: calc(64px + var(--jf-space-3));
  width: 260px;
  max-height: calc(100dvh - 64px - var(--jf-space-6));
  flex-shrink: 0;
  display: flex;
  flex-direction: column;
  background: var(--jf-color-card);
  border: 1px solid var(--jf-color-border);
  border-radius: var(--jf-radius-lg);
  box-shadow: var(--jf-shadow-sm);
  overflow: hidden;
}

.log-sidebar-header {
  padding: 1rem 1rem 0.75rem;
  border-bottom: 1px solid var(--jf-color-border);
}

.log-sidebar-list {
  flex: 1;
  overflow-y: auto;
  padding: 0.5rem 0;
}

.log-sidebar-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.5rem;
  padding: 0.6rem 1rem;
  cursor: pointer;
  border-radius: 0;
  transition: background 0.15s;
}

.log-sidebar-item:hover {
  background: var(--p-content-hover-background);
}

.log-sidebar-item--active {
  background: var(--jf-color-selected);
  color: var(--jf-color-selected-text);
  font-weight: 600;
  border-left: 3px solid var(--jf-color-primary);
}

.log-sidebar-item-name {
  flex: 1;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: 0.9rem;
}

/* ── Right content panel ─────────────────────────────────────────────── */
.log-content {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: var(--jf-space-2);
}

.filters-row {
  display: flex;
  gap: 0.75rem;
  align-items: center;
  flex-wrap: wrap;
}

.search-input {
  flex: 1;
  min-width: 200px;
}

.filter-select {
  min-width: 160px;
}

.log-table-card {
  min-width: 0;
}

/* ── Table / card states ─────────────────────────────────────────────── */
.empty-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 0.5rem;
  padding: 2rem;
  color: var(--p-text-muted-color);
}

.empty-state i {
  font-size: 2rem;
}

.notes-cell--concealed {
  color: var(--p-text-muted-color);
  font-style: italic;
}

.notes-cell {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  max-width: 280px;
}

.member-link {
  color: var(--p-primary-color);
  text-decoration: none;
}

.member-link:hover {
  text-decoration: underline;
}

/* ── Mobile ──────────────────────────────────────────────────────────── */
.mobile-log-list {
  display: none;
}

.mobile-pagination {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 1rem;
}

@media (max-width: 768px) {
  .log-master-detail {
    flex-direction: column;
    align-items: stretch;
  }

  .log-sidebar {
    position: static;
    width: 100%;
    max-height: 180px;
  }

  .log-sidebar-list {
    display: flex;
    flex-direction: row;
    flex-wrap: nowrap;
    overflow-x: auto;
    padding: 0.25rem 0.5rem;
    gap: 0.25rem;
  }

  .log-sidebar-item {
    flex-shrink: 0;
    border-radius: 1rem;
    padding: 0.4rem 0.75rem;
    border: 1px solid var(--jf-color-border);
    white-space: nowrap;
  }

  .log-sidebar-item--active {
    border-left: 1px solid var(--jf-color-primary);
    border-color: var(--jf-color-primary);
  }

  .log-table-card {
    display: none;
  }

  .mobile-log-list {
    display: block;
  }

  .mobile-event-header {
    display: flex;
    align-items: center;
    gap: 0.5rem;
  }
}

.date-range { display: grid; grid-template-columns: repeat(auto-fit, minmax(10rem, 1fr)); gap: var(--jf-space-1); }
</style>

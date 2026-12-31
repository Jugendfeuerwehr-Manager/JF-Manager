<template>
  <AppPage class="service-attendance">
    <OverviewHeader
      :title="head && !state ? head.topic || 'Dienst ohne Thema' : 'Dienst'"
      :eyebrow="head && !state ? dateLine : undefined"
      :subtitle="service && !state ? service.place || undefined : undefined"
      :back-to="{ name: 'servicebook' }"
      back-label="Dienstbuch"
    >
      <template v-if="service && !state" #actions>
        <DeleteServiceButton :service="service" :disabled="saving" />
      </template>
    </OverviewHeader>
    <StateView v-if="state" :kind="state" title="Dienst konnte nicht geladen werden" @retry="load" />

    <template v-if="!state">
      <div class="tabs" role="tablist" aria-label="Dienstbereiche" @keydown="onTabKey">
        <button
          v-for="t in visibleTabs"
          :id="`tab-${t.id}`"
          :key="t.id"
          type="button"
          role="tab"
          class="tab"
          :aria-selected="tab === t.id"
          :aria-controls="`panel-${t.id}`"
          :tabindex="tab === t.id ? 0 : -1"
          @click="selectTab(t.id)"
        >{{ t.label }}</button>
      </div>

      <div :id="`panel-${tab}`" role="tabpanel" :aria-labelledby="`tab-${tab}`" class="panel" tabindex="0">
        <template v-if="tab === 'details'">
          <ServiceForm
            v-if="canEdit"
            :initial-data="servicebookStore.currentService"
            :loading="saving"
            submit-label="Änderungen speichern"
            @submit="save"
            @cancel="router.push({ name: 'servicebook' })"
          />
          <dl v-else-if="service" class="service-facts">
            <div><dt>Termin</dt><dd>{{ dateLine }}</dd></div>
            <div><dt>Ort</dt><dd>{{ service.place || '–' }}</dd></div>
            <div><dt>Leitung</dt><dd>{{ leaders || '–' }}</dd></div>
            <div><dt>Beschreibung</dt><dd class="service-facts__text">{{ service.description || '–' }}</dd></div>
            <div v-if="annualReport && describe(service.report_category)"><dt>Jahresmeldung</dt><dd>{{ describe(service.report_category) }}</dd></div>
            <div><dt>Besondere Vorkommnisse</dt><dd class="service-facts__text">{{ service.events || '–' }}</dd></div>
          </dl>
        </template>
        <ServiceRegistrations
          v-else-if="tab === 'registrations'"
          :data="store.registrations"
          :loading="store.registrationsLoading"
          :error="store.registrationsError"
          @retry="loadRegistrations(false)"
        />
        <AttendanceManager
          v-else-if="tab === 'attendance'"
          ref="manager"
          :service-id="serviceId"
          fixed-kind="member"
          :registrations="store.registrations"
          :feedback-counts="feedbackCounts"
          @takeover="sheetOpen = true"
          @feedback="(person) => (feedbackFor = person)"
        />
        <AttendanceManager v-else-if="tab === 'staff'" ref="manager" :service-id="serviceId" fixed-kind="staff" @takeover="staffSheetOpen = true" />
        <ServiceEventsNote v-else-if="service" :service-id="serviceId" :events="service.events" />
      </div>
    </template>

    <EntryFormSheet
      v-if="feedbackFor && service"
      :member-id="feedbackFor.id"
      :member-name="feedbackFor.name"
      :service-id="serviceId"
      :service-label="feedbackLabel"
      :service-date="serviceDate"
      :can-manage-parent-notes="true"
      :existing-count="feedbackCounts?.[feedbackFor.id] ?? 0"
      :history-to="{ name: 'member-detail', params: { id: feedbackFor.id }, query: { tab: 'events' } }"
      @close="feedbackFor = null"
      @saved="onFeedbackSaved"
    />

    <StaffTakeoverSheet v-if="staffSheetOpen" :service-id="serviceId" @close="staffSheetOpen = false" @applied="manager?.refresh()" />
    <ExcusedTakeoverSheet
      v-if="sheetOpen"
      :service-id="serviceId"
      @close="sheetOpen = false"
      @applied="onApplied"
    />
  </AppPage>
</template>

<script setup lang="ts">
import DeleteServiceButton from '@/components/servicebook/molecules/DeleteServiceButton.vue'
import AppPage from '@/components/layout/AppPage.vue'
import OverviewHeader from '@/components/layout/OverviewHeader.vue'
import { computed, nextTick, onMounted, onUnmounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { servicesApi } from '@/api/servicebook'
import type { ServiceDetail } from '@/types/servicebook'
import { classifyApiError } from '@/utils/apiError'
import StateView, { stateForError } from '@/components/common/StateView.vue'
import AttendanceManager from '@/components/servicebook/organisms/AttendanceManager.vue'
import ServiceRegistrations from '@/components/servicebook/organisms/ServiceRegistrations.vue'
import ServiceEventsNote from '@/components/servicebook/organisms/ServiceEventsNote.vue'
import ExcusedTakeoverSheet from '@/components/servicebook/organisms/ExcusedTakeoverSheet.vue'
import StaffTakeoverSheet from '@/components/servicebook/organisms/StaffTakeoverSheet.vue'
import ServiceForm from '@/components/servicebook/organisms/ServiceForm.vue'
import EntryFormSheet from '@/components/members/organisms/EntryFormSheet.vue'
import { useEventsStore } from '@/stores/events'
import type { Event } from '@/types/events'
import { toIsoDateLocal } from '@/utils/dateParsing'
import { useServiceRegistrationsStore } from '@/stores/serviceRegistrations'
import { useServicebookStore } from '@/stores/servicebook'
import { useAuthStore } from '@/stores/auth'
import { useClientConfiguration } from '@/composables/useClientConfiguration'
import { useAnnualReportModule } from '@/composables/useAnnualReportModule'
import { useToast } from 'primevue/usetoast'
import type { ServiceFormData } from '@/types/servicebook'
import { getApiErrorMessage } from '@/utils/apiError'

// One service page for every entry point (list, planner, run, dashboard): data, registrations,
// attendance, staff and notes. The route only picks the first tab.
type TabId = 'details' | 'registrations' | 'attendance' | 'staff' | 'events'
const { configuration } = useClientConfiguration()
const { enabled: annualReport, describe } = useAnnualReportModule()
const tabs = computed<Array<{ id: TabId; label: string }>>(() => [
  { id: 'details', label: 'Dienstdaten' },
  { id: 'registrations', label: 'Meldungen' },
  { id: 'attendance', label: 'Anwesenheit' },
  { id: 'staff', label: configuration.staff_label },
  { id: 'events', label: 'Vorkommnisse' },
])

const route = useRoute()
const router = useRouter()
const toast = useToast()
const store = useServiceRegistrationsStore()
const servicebookStore = useServicebookStore()
const auth = useAuthStore()
const saving = ref(false)
const serviceId = computed(() => Number(route.params.id))
const service = ref<ServiceDetail | null>(null)
const state = ref<'forbidden' | 'offline' | 'error' | null>(null)
const sheetOpen = ref(false)
const staffSheetOpen = ref(false)
const manager = ref<{ refresh: () => Promise<void> } | null>(null)
const eventsStore = useEventsStore()
/** Person whose feedback sheet is open (issue #58). */
const feedbackFor = ref<{ id: number; name: string } | null>(null)
/** Feedback for parents per member of this service; null without the right (button hidden). */
const feedbackCounts = computed<Record<number, number> | null>(() => {
  if (!service.value?.can_write_parent_notes) return null
  const counts: Record<number, number> = {}
  for (const entry of eventsStore.serviceEvents) {
    if (entry.service !== serviceId.value || !entry.parent_visible) continue
    counts[entry.member] = (counts[entry.member] ?? 0) + 1
  }
  return counts
})
const serviceDate = computed(() => (service.value ? toIsoDateLocal(new Date(service.value.start)) : null))
const feedbackLabel = computed(() => {
  if (!service.value) return ''
  const day = new Date(service.value.start).toLocaleDateString('de-DE', { day: '2-digit', month: '2-digit', year: 'numeric' })
  return service.value.topic ? `${day} · ${service.value.topic}` : day
})

function onFeedbackSaved(entry: Event) {
  feedbackFor.value = null
  toast.add({
    severity: 'success',
    summary: 'Gespeichert',
    detail: entry.parent_visible ? 'Rückmeldung gespeichert, Eltern werden benachrichtigt' : 'Eintrag gespeichert',
    life: 3000,
  })
}

/** Department-scoped right to edit the service data (same rule as deleting). */
const canEdit = computed(() => {
  const user = auth.user
  if (!user || !service.value) return false
  if (user.is_superuser) return true
  const has = (permissions: string[]) => permissions.includes('servicebook.change_service') || permissions.includes('change_service')
  return has(user.permissions) || user.department_roles.some((role) => role.department_id === service.value?.department && has(role.permissions))
})
// The data tab already contains the notes field for editors.
const visibleTabs = computed(() => tabs.value.filter((t) => !(t.id === 'events' && canEdit.value)))
const leaders = computed(() => (service.value?.operations_manager ?? []).map((m) => m.full_name || m.username).join(', '))

/** The attendance route keeps opening on "Anwesenheit" (taking attendance on site); all others on "Dienstdaten". */
function initialTab(): TabId {
  const q = route.query.tab
  if (typeof q === 'string' && tabs.value.some((t) => t.id === q)) return q as TabId
  return route.name === 'service-attendance' ? 'attendance' : 'details'
}
const tab = ref<TabId>(initialTab())

function selectTab(id: TabId) {
  tab.value = id
  void router.replace({ query: { ...route.query, tab: id } })
}

function onTabKey(event: KeyboardEvent) {
  const keys = ['ArrowRight', 'ArrowLeft', 'Home', 'End']
  if (!keys.includes(event.key)) return
  event.preventDefault()
  const list = visibleTabs.value
  const i = list.findIndex((t) => t.id === tab.value)
  const next = event.key === 'Home' ? 0 : event.key === 'End' ? list.length - 1 : (i + (event.key === 'ArrowRight' ? 1 : -1) + list.length) % list.length
  selectTab(list[next]!.id)
  void nextTick(() => document.getElementById(`tab-${list[next]!.id}`)?.focus())
}

async function load() {
  state.value = null
  try {
    service.value = (await servicesApi.get(serviceId.value)).data
    if (service.value.can_write_parent_notes) void eventsStore.fetchEventsForService(serviceId.value)
    // The form edits the store copy; failures there show in the page state above.
    void Promise.resolve(servicebookStore.fetchService(serviceId.value)).catch(() => {})
  } catch (error) {
    state.value = stateForError(classifyApiError(error))
  }
}

async function save(data: ServiceFormData) {
  saving.value = true
  try {
    await servicebookStore.updateService(serviceId.value, data)
    service.value = (await servicesApi.get(serviceId.value)).data
    toast.add({ severity: 'success', summary: 'Gespeichert', detail: 'Dienst wurde aktualisiert', life: 3000 })
  } catch (err) {
    toast.add({ severity: 'error', summary: 'Fehler', detail: getApiErrorMessage(err, 'Fehler beim Speichern des Dienstes'), life: 8000 })
  } finally {
    saving.value = false
  }
}

async function loadRegistrations(quiet: boolean) {
  await store.fetchRegistrations(serviceId.value, quiet)
}

async function onApplied() {
  await Promise.all([loadRegistrations(true), manager.value?.refresh()])
}

/** The list the service was opened from already knows what it is about; the rest follows. */
const head = computed(() => service.value ?? [...servicebookStore.services, ...Object.values(store.overview).flat()].find((entry) => entry.id === serviceId.value) ?? null)

const dateLine = computed(() => {
  if (!head.value) return ''
  const start = new Date(head.value.start)
  const end = new Date(head.value.end)
  const day = start.toLocaleDateString('de-DE', { weekday: 'short', day: '2-digit', month: '2-digit', year: 'numeric' })
  const time = (d: Date) => d.toLocaleTimeString('de-DE', { hour: '2-digit', minute: '2-digit' })
  return `${day} · ${time(start)}–${time(end)}`
})

let timer: ReturnType<typeof setInterval> | undefined
onMounted(() => {
  store.reset()
  void load()
  void loadRegistrations(false)
  // Registrations change slowly; attendance has its own 3 s sync.
  timer = setInterval(() => { if (!document.hidden && tab.value !== 'events' && tab.value !== 'details') void loadRegistrations(true) }, 15000)
})
onUnmounted(() => clearInterval(timer))
watch(serviceId, () => { store.reset(); void load(); void loadRegistrations(false) })
</script>

<style scoped>
.service-facts { display: grid; gap: var(--jf-space-1-5); margin: 0; }
.service-facts div { display: grid; gap: 2px; }
.service-facts dt { color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); font-weight: var(--jf-weight-semibold); }
.service-facts dd { margin: 0; }
.service-facts__text { white-space: pre-wrap; overflow-wrap: anywhere; }

.tabs {
  display: flex;
  gap: 2px;
  overflow-x: auto;
  scrollbar-width: none;
  border-bottom: 1px solid var(--jf-color-border);
}

.tab {
  min-height: 3rem;
  padding: 0 var(--jf-space-0-5);
  border: 0;
  border-bottom: 3px solid transparent;
  background: transparent;
  color: var(--jf-color-text-muted);
  font: inherit;
  font-size: var(--jf-text-sm);
  font-weight: var(--jf-weight-semibold);
  cursor: pointer;
  flex: 1 0 auto;
  white-space: nowrap; /* whole words; the bar scrolls instead of breaking labels */
}

.tab[aria-selected='true'] {
  border-bottom-color: var(--jf-color-primary);
  color: var(--jf-color-text);
}

.panel { min-width: 0; }
.panel:focus-visible { outline: var(--jf-focus-ring); outline-offset: 2px; }

@media (max-width: 767px) {
  .tab { font-size: var(--jf-text-xs); }
}
</style>

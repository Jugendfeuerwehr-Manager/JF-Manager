<template>
  <div class="events-manager">
    <div class="section-header">
      <Button
        label="Neuer Eintrag"
        icon="pi pi-plus"
        @click="openCreate"
        :disabled="eventsStore.loading"
      />
      <SegmentedControl
        v-if="canManageParentNotes && sortedEvents.some(e => e.parent_visible)"
        v-model="filter"
        :options="filterOptions"
        label="Einträge filtern"
      />
    </div>

    <Message v-if="eventsStore.error" severity="error" :closable="false">{{ eventsStore.error }}</Message>

    <div v-if="eventsStore.loading && !sortedEvents.length" class="loading-container">
      <ProgressSpinner />
    </div>

    <div v-else-if="!sortedEvents.length" class="empty-state">
      <i class="pi pi-calendar"></i>
      <p>Noch keine Einträge vorhanden</p>
      <Button label="Ersten Eintrag erstellen" icon="pi pi-plus" @click="openCreate" />
    </div>

    <ul v-else class="entries" aria-label="Einträge">
      <li v-for="event in visibleEvents" :key="event.id" class="entry" :class="{ 'entry--parents': event.parent_visible }">
        <div class="entry__header">
          <span class="entry__date"><i class="pi pi-calendar" aria-hidden="true"></i>{{ formatDate(event.datetime) }}<template v-if="event.end_date"> – {{ formatDate(event.end_date) }}</template></span>
          <Tag :value="formatEventTypeLabel(event.event_type)" severity="secondary" />
          <Tag v-if="event.parent_visible" severity="danger" icon="pi pi-eye" value="Für Eltern sichtbar" />
          <Tag v-if="event.synced_from" severity="info" icon="pi pi-sync" :value="`Abgeglichen mit ${event.synced_from}`" />
        </div>
        <p v-if="event.title" class="entry__title">{{ event.title }}</p>
        <RouterLink v-if="event.service && event.service_label" class="entry__service" :to="{ name: 'service-attendance', params: { id: event.service } }">
          <i class="pi pi-book" aria-hidden="true"></i>Dienst: {{ event.service_label }}
        </RouterLink>

        <EntryText :entry="event" />

        <div class="entry__footer">
          <div class="entry__meta">
            <EntryAuthor :name="event.created_by_name" :at="event.created_at" />
            <small v-if="event.published_at" class="entry__published">Eltern informiert am {{ formatDateTime(event.published_at) }}</small>
          </div>
          <div class="entry__actions">
            <Button
              icon="pi pi-pencil"
              text
              rounded
              severity="secondary"
              :aria-label="`Eintrag vom ${formatDate(event.datetime)} bearbeiten`"
              v-tooltip.top="'Bearbeiten'"
              :loading="eventsStore.revealing === event.id"
              @click="openEdit(event)"
            />
            <Button
              icon="pi pi-trash"
              text
              rounded
              severity="danger"
              :aria-label="`Eintrag vom ${formatDate(event.datetime)} löschen`"
              v-tooltip.top="'Löschen'"
              @click="confirmDeleteEvent(event)"
            />
          </div>
        </div>
      </li>
    </ul>

    <EntryFormSheet
      v-if="formOpen"
      :member-id="memberId"
      :member-name="memberName"
      :entry="editingEvent"
      :can-manage-parent-notes="canManageParentNotes"
      @close="closeForm"
      @saved="onSaved"
    />
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted, onBeforeUnmount, computed } from 'vue'
import { useToast } from 'primevue/usetoast'
import { useConfirm } from 'primevue/useconfirm'
import Button from 'primevue/button'
import Message from 'primevue/message'
import Tag from 'primevue/tag'
import ProgressSpinner from 'primevue/progressspinner'
import EntryAuthor from '@/components/common/EntryAuthor.vue'
import SegmentedControl from '@/components/common/SegmentedControl.vue'
import EntryText from '@/components/members/molecules/EntryText.vue'
import EntryFormSheet from '@/components/members/organisms/EntryFormSheet.vue'
import { useEventsStore } from '@/stores/events'
import type { Event, EventType } from '@/types/events'
import { getApiErrorMessage } from '@/utils/apiError'

interface Props {
  memberId: number
  memberName?: string
  /** From the member record: the parent-notes right in one of the member's departments (issue #58). */
  canManageParentNotes?: boolean
}

const props = withDefaults(defineProps<Props>(), { memberName: '', canManageParentNotes: false })
const toast = useToast()
const confirm = useConfirm()
const eventsStore = useEventsStore()

const formOpen = ref(false)
const editingEvent = ref<Event | null>(null)
const filter = ref<'all' | 'parents'>('all')
const filterOptions = [
  { label: 'Alle', value: 'all' as const },
  { label: 'Für Eltern', value: 'parents' as const },
]

const sortedEvents = computed(() => eventsStore.getEventsByMember(props.memberId))
const visibleEvents = computed(() =>
  filter.value === 'parents' ? sortedEvents.value.filter(e => e.parent_visible) : sortedEvents.value,
)

onMounted(() => {
  void eventsStore.fetchEventsForMember(props.memberId).catch(() => undefined)
  void eventsStore.fetchEventTypes().catch(() => undefined)
})

// Revealed texts never outlive the view (like health notes).
onBeforeUnmount(() => eventsStore.forgetText())

function openCreate() {
  editingEvent.value = null
  formOpen.value = true
}

async function openEdit(event: Event) {
  // The text of an entry shown to parents is loaded first: fresh confirmation, logged.
  if (event.concealed && event.has_text && eventsStore.revealedTexts[event.id] === undefined) {
    if (!(await eventsStore.revealText(event.id))) return
  }
  editingEvent.value = event
  formOpen.value = true
}

function closeForm() {
  formOpen.value = false
  editingEvent.value = null
}

function onSaved(event: Event) {
  const announced = event.parent_visible && !editingEvent.value?.published_at
  closeForm()
  toast.add({
    severity: 'success',
    summary: 'Gespeichert',
    detail: announced ? 'Eintrag gespeichert, Eltern werden benachrichtigt' : 'Eintrag gespeichert',
    life: 3000,
  })
}

function confirmDeleteEvent(event: Event) {
  confirm.require({
    message: event.parent_visible
      ? 'Der Eintrag verschwindet auch aus dem Elternportal. Wirklich löschen?'
      : 'Möchten Sie diesen Eintrag wirklich löschen?',
    header: 'Eintrag löschen',
    icon: 'pi pi-exclamation-triangle',
    acceptLabel: 'Ja, löschen',
    rejectLabel: 'Abbrechen',
    acceptClass: 'p-button-danger',
    accept: () => deleteEvent(event.id),
  })
}

async function deleteEvent(id: number) {
  try {
    await eventsStore.deleteEvent(id)
    toast.add({ severity: 'success', summary: 'Gelöscht', detail: 'Eintrag wurde gelöscht', life: 3000 })
  } catch (err) {
    toast.add({ severity: 'error', summary: 'Fehler', detail: getApiErrorMessage(err, 'Eintrag konnte nicht gelöscht werden'), life: 8000 })
  }
}

function formatDate(dateString: string): string {
  return new Date(dateString).toLocaleDateString('de-DE', { year: 'numeric', month: '2-digit', day: '2-digit' })
}

function formatDateTime(value: string): string {
  return new Date(value).toLocaleString('de-DE', { day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit' })
}

function formatEventTypeLabel(eventType?: EventType | null): string {
  if (!eventType) return 'Unbekannter Typ'
  return eventType.department === null ? `${eventType.name} (Global)` : eventType.name
}
</script>

<style scoped>
.entry__title { margin: 0; font-weight: 600; }
.events-manager { display: flex; flex-direction: column; gap: 1rem; }
.section-header { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 0.75rem; }
.loading-container { display: flex; justify-content: center; padding: 3rem; }
.empty-state {
  display: flex; flex-direction: column; align-items: center; gap: 1rem; padding: 3rem; text-align: center;
  border: 2px dashed var(--p-content-border-color); border-radius: var(--p-border-radius-md, 8px);
}
.empty-state i { font-size: 3rem; color: var(--p-text-muted-color); }
.empty-state p { margin: 0; color: var(--p-text-muted-color); }
.entries { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 0.75rem; }
.entry {
  display: flex; flex-direction: column; gap: 0.75rem; padding: 1rem;
  border: 1px solid var(--p-content-border-color); border-radius: var(--p-border-radius-lg, 12px);
  background: var(--p-content-background);
}
.entry--parents { border-color: color-mix(in srgb, var(--p-red-500), transparent 60%); }
.entry__header { display: flex; flex-wrap: wrap; align-items: center; gap: 0.5rem; }
.entry__date { display: inline-flex; align-items: center; gap: 0.4rem; font-weight: 600; font-size: 0.9rem; }
.entry__service { display: inline-flex; align-items: center; gap: 0.4rem; min-height: 2rem; font-size: 0.875rem; font-weight: 600; }
.entry__footer { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 0.5rem; padding-top: 0.5rem; border-top: 1px solid var(--p-content-border-color); }
.entry__meta { display: flex; flex-direction: column; gap: 0.15rem; }
.entry__published { color: var(--p-text-muted-color); font-size: 0.8rem; }
.entry__actions { display: flex; gap: 0.25rem; }
.entry__actions :deep(.p-button) { min-width: 44px; min-height: 44px; }

@media (max-width: 640px) {
  .section-header { flex-direction: column; align-items: stretch; }
}
</style>

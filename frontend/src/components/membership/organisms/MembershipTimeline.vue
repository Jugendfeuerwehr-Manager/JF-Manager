<template>
  <section class="timeline" aria-labelledby="membership-timeline-heading">
    <header class="timeline__head">
      <h2 id="membership-timeline-heading">Mitgliedschaft</h2>
      <p class="timeline__hint">Zugänge, Stufenwechsel und Abgänge.<template v-if="annualReport"> Daraus entsteht die Jahresmeldung.</template></p>
    </header>

    <p v-if="store.loading" class="timeline__state">Lade Verlauf …</p>
    <p v-else-if="store.error" class="timeline__state timeline__state--error" role="alert">{{ store.error }}</p>
    <p v-else-if="!store.events.length" class="timeline__state">Noch keine Einträge.</p>

    <p v-if="store.actionError" class="timeline__state timeline__state--error" role="alert">{{ store.actionError }}</p>
    <ol v-if="!store.loading && !store.error && store.events.length" class="timeline__list">
      <li v-for="event in store.events" :key="event.id" class="timeline__item" :data-kind="direction(event)">
        <span class="timeline__dot" aria-hidden="true"></span>
        <div class="timeline__body">
          <p class="timeline__title">
            <strong>{{ event.kind_label }}</strong>
            <span v-if="event.department_name" class="timeline__meta"> · {{ event.department_name }}</span>
          </p>
          <p class="timeline__meta">
            <time :datetime="event.date">{{ formatDate(event.date) }}</time>
            <template v-if="event.from_status_name || event.to_status_name">
              · {{ event.from_status_name ?? '–' }} → {{ event.to_status_name ?? '–' }}
            </template>
            <template v-if="event.exit_reason_label"> · Grund: {{ event.exit_reason_label }}</template>
            <template v-if="event.created_by_name"> · eingetragen von {{ event.created_by_name }}</template>
          </p>
          <p v-if="annualReport" class="timeline__meta timeline__report">{{ reportLine(event) }}</p>

          <div v-if="annualReport && needsReason(event)" class="timeline__fix">
            <label :for="`reason-${event.id}`">Grund fehlt für die Jahresmeldung</label>
            <select
              v-if="canEdit"
              :id="`reason-${event.id}`"
              class="timeline__select"
              :disabled="savingId === event.id"
              @change="completeExit(event, ($event.target as HTMLSelectElement).value as ExitReason | 'exit_ea')"
            >
              <option value="" selected disabled>Grund wählen …</option>
              <option value="exit_ea">{{ EXIT_KIND_LABELS.exit_ea }}</option>
              <option v-for="(label, value) in EXIT_REASON_LABELS" :key="value" :value="value">{{ label }}</option>
            </select>
          </div>

          <div v-if="canEdit && direction(event) !== 'stage'" class="timeline__remove">
            <button v-if="confirmingId !== event.id" type="button" class="timeline__button" @click="confirmingId = event.id">
              Falschen Eintrag entfernen
            </button>
            <template v-else>
              <span>Eintrag löschen?<template v-if="annualReport"> Er zählt dann in keiner offenen Jahresmeldung mehr.</template></span>
              <button type="button" class="timeline__button timeline__button--danger" :disabled="savingId === event.id" @click="remove(event)">
                Löschen
              </button>
              <button type="button" class="timeline__button" @click="confirmingId = null">Abbrechen</button>
            </template>
          </div>
        </div>
      </li>
    </ol>
  </section>
</template>

<script setup lang="ts">
import { onMounted, ref, watch } from 'vue'
import { useAnnualReportModule } from '@/composables/useAnnualReportModule'
import { useMembershipStore } from '@/stores/membership'
import { EXIT_KIND_LABELS, EXIT_REASON_LABELS, type ExitReason, type MembershipEvent } from '@/types/membership'

interface Props {
  memberId: number
  canEdit?: boolean
}

const props = withDefaults(defineProps<Props>(), { canEdit: false })
const store = useMembershipStore()
const { enabled: annualReport } = useAnnualReportModule()
const savingId = ref<number | null>(null)
const confirmingId = ref<number | null>(null)

const formatDate = (iso: string) => new Date(`${iso}T00:00:00`).toLocaleDateString('de-DE')

function direction(event: MembershipEvent) {
  if (event.kind.startsWith('joined')) return 'join'
  if (event.kind.startsWith('exit')) return 'exit'
  return 'stage'
}

/** Where the movement counts, so changes in the member form can be traced to the report. */
function reportLine(event: MembershipEvent) {
  if (direction(event) === 'stage') return 'Zählt in der Jahresmeldung nicht als Zu- oder Abgang'
  const department = event.department_name ? ` ${event.department_name}` : ''
  return `Jahresmeldung ${event.date.slice(0, 4)}${department}: ${event.kind_label}`
}

function needsReason(event: MembershipEvent) {
  return event.kind === 'exit_other' && !event.exit_reason
}

/** A missing reason, or the move into the Einsatzabteilung, which needs none. */
async function completeExit(event: MembershipEvent, choice: ExitReason | 'exit_ea') {
  if (!choice) return
  savingId.value = event.id
  try {
    await store.correctEvent(event.id, choice === 'exit_ea' ? { kind: 'exit_ea' } : { exit_reason: choice })
  } catch {
    // store.actionError is shown above the list
  } finally {
    savingId.value = null
  }
}

async function remove(event: MembershipEvent) {
  savingId.value = event.id
  try {
    await store.removeEvent(event.id)
  } catch {
    // store.actionError is shown above the list
  } finally {
    savingId.value = null
    confirmingId.value = null
  }
}

onMounted(() => store.fetchMemberEvents(props.memberId))
watch(
  () => props.memberId,
  (id) => store.fetchMemberEvents(id)
)
</script>

<style scoped>
.timeline__head h2 {
  margin: 0;
  font-size: 1rem;
  font-weight: var(--jf-weight-semibold);
}

.timeline__hint,
.timeline__state,
.timeline__meta {
  margin: 0;
  font-size: 0.875rem;
  color: var(--jf-color-text-muted);
}

.timeline__state {
  padding: var(--jf-space-2) 0;
}

.timeline__state--error {
  color: var(--jf-color-danger);
}

.timeline__list {
  list-style: none;
  margin: var(--jf-space-2) 0 0;
  padding: 0;
  border-left: 2px solid var(--jf-color-border);
}

.timeline__item {
  position: relative;
  padding: 0 0 var(--jf-space-2) var(--jf-space-2);
}

.timeline__dot {
  position: absolute;
  left: -7px;
  top: 0.3rem;
  width: 12px;
  height: 12px;
  border-radius: 50%;
  background: var(--jf-color-text-muted);
}

.timeline__item[data-kind='join'] .timeline__dot {
  background: var(--jf-color-success);
}

.timeline__item[data-kind='exit'] .timeline__dot {
  background: var(--jf-color-danger);
}

.timeline__report {
  font-style: italic;
}

.timeline__title {
  margin: 0;
}

.timeline__fix {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--jf-space-1);
  margin-top: var(--jf-space-1);
  padding: var(--jf-space-1) var(--jf-space-1-5);
  border-radius: var(--jf-radius-md);
  background: var(--jf-color-ground);
  font-size: 0.875rem;
}

.timeline__remove {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--jf-space-1);
  font-size: 0.875rem;
}

.timeline__button {
  min-height: 44px;
  padding: 0;
  border: 0;
  background: none;
  color: var(--jf-color-text-muted);
  font: inherit;
  text-decoration: underline;
  cursor: pointer;
}

.timeline__button--danger {
  color: var(--jf-color-danger);
  font-weight: var(--jf-weight-semibold);
}

.timeline__select {
  min-height: 44px;
  padding: 0 var(--jf-space-1);
  border: 1px solid var(--jf-color-border);
  border-radius: var(--jf-radius-md);
  background: var(--jf-color-card);
  color: inherit;
  font: inherit;
}
</style>

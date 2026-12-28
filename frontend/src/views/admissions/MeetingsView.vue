<template>
  <AppPage class="adm-page">
    <OverviewHeader title="Sitzungen" subtitle="Beschlüsse des Gremiums über mehrere Anträge gesammelt erfassen.">
      <template #actions>
        <AdmButton v-if="canCreate" variant="primary" icon="pi pi-plus" @click="openCreate">Sitzung anlegen</AdmButton>
      </template>
    </OverviewHeader>

    <p v-if="store.error" class="adm-page__error" role="alert">{{ store.error }}</p>

    <div class="adm-table-wrap">
      <table class="adm-table">
        <caption class="sr-only">Sitzungen</caption>
        <thead>
          <tr>
            <th scope="col">Datum</th>
            <th scope="col">Gremium</th>
            <th scope="col">Protokoll</th>
            <th scope="col">Beschlüsse</th>
            <th scope="col"><span class="sr-only">Aktionen</span></th>
          </tr>
        </thead>
        <tbody>
          <tr v-if="!store.meetings.length">
            <td colspan="5" class="adm-table__empty">{{ store.loading ? 'Lade …' : 'Noch keine Sitzung.' }}</td>
          </tr>
          <tr v-for="meeting in store.meetings" :key="meeting.id">
            <td>{{ formatDate(meeting.date) }}</td>
            <td>{{ meeting.body }}</td>
            <td>{{ meeting.protocol_ref || '–' }}</td>
            <td>{{ meeting.decision_count }}</td>
            <td class="adm-table__actions">
              <AdmButton v-if="canDecide" icon="pi pi-check-square" @click="openDecide(meeting)">Beschließen</AdmButton>
              <AdmButton
                v-if="meeting.can_edit"
                variant="ghost"
                icon="pi pi-pencil"
                :aria-label="`Sitzung vom ${formatDate(meeting.date)} bearbeiten`"
                @click="openEdit(meeting)"
              >
                Bearbeiten
              </AdmButton>
              <AdmButton
                v-if="meeting.can_edit"
                variant="ghost"
                icon="pi pi-trash"
                :aria-label="`Sitzung vom ${formatDate(meeting.date)} löschen`"
                @click="openRemoval(meeting)"
              >
                Löschen
              </AdmButton>
            </td>
          </tr>
        </tbody>
      </table>
    </div>

    <AppDialog v-model:visible="editOpen" :header="editing ? 'Sitzung bearbeiten' : 'Sitzung anlegen'" :style="{ width: '34rem' }">
      <form id="meeting-form" class="adm-form" @submit.prevent="saveMeeting">
        <p v-if="store.error" class="adm-page__error" role="alert">{{ store.error }}</p>
        <p v-if="sealedFieldsLocked" class="meeting__hint">
          <i class="pi pi-lock" aria-hidden="true"></i>
          In dieser Sitzung wurden schon Beschlüsse versiegelt. Abteilung, Datum und Protokoll stehen darin und lassen sich
          nicht mehr ändern. Ist hier etwas falsch, die Sitzung löschen (das hebt ihre Beschlüsse auf) und neu anlegen.
        </p>
        <AdmField input-id="m-department" label="Abteilung" required>
          <select id="m-department" v-model.number="draft.department" class="adm-input" required :disabled="sealedFieldsLocked">
            <option v-for="department in departments.departments" :key="department.id" :value="department.id">{{ department.name }}</option>
          </select>
        </AdmField>
        <AdmField input-id="m-body" label="Gremium" required>
          <input id="m-body" v-model="draft.body" class="adm-input" required maxlength="100" />
        </AdmField>
        <AdmField input-id="m-date" label="Datum" required>
          <input id="m-date" v-model="draft.date" type="date" class="adm-input" required :disabled="sealedFieldsLocked" />
        </AdmField>
        <AdmField input-id="m-protocol" label="Protokoll (Verweis)">
          <input id="m-protocol" v-model="draft.protocol_ref" class="adm-input" maxlength="200" :disabled="sealedFieldsLocked" />
        </AdmField>
        <AdmField input-id="m-note" label="Notiz">
          <textarea id="m-note" v-model="draft.note" class="adm-input" rows="3"></textarea>
        </AdmField>
      </form>
      <template #footer>
        <AdmButton variant="ghost" @click="editOpen = false">Abbrechen</AdmButton>
        <AdmButton variant="primary" type="submit" form="meeting-form" icon="pi pi-check" :loading="store.saving">
          {{ editing ? 'Speichern' : 'Anlegen' }}
        </AdmButton>
      </template>
    </AppDialog>

    <AppDialog v-model:visible="decideOpen" :header="selected ? `${selected.body} am ${formatDate(selected.date)}` : ''" :style="{ width: '34rem' }">
      <form v-if="selected" id="decide-form" class="adm-form" @submit.prevent="decide">
        <p v-if="store.error" class="adm-page__error" role="alert">{{ store.error }}</p>
        <fieldset class="meeting__list">
          <legend>Offene Anträge</legend>
          <p v-if="!openApplications.length" class="adm-page__lead">Keine offenen Anträge in dieser Abteilung.</p>
          <label v-for="application in openApplications" :key="application.id" class="meeting__choice">
            <input v-model="chosen" type="checkbox" class="adm-check" :value="application.id" />
            {{ application.applicant_name }} ({{ new Date(application.submitted_at).toLocaleDateString('de-DE') }})
          </label>
        </fieldset>
        <AdmField input-id="b-outcome" label="Ergebnis für alle gewählten">
          <select id="b-outcome" v-model="outcome" class="adm-input">
            <option value="approved">Aufnahme angenommen</option>
            <option value="deferred">Zurückgestellt</option>
            <option value="rejected">Abgelehnt</option>
          </select>
        </AdmField>
      </form>
      <template #footer>
        <AdmButton variant="ghost" @click="decideOpen = false">Abbrechen</AdmButton>
        <AdmButton variant="primary" type="submit" form="decide-form" icon="pi pi-check" :loading="store.saving" :disabled="!chosen.length">
          {{ chosen.length }} Beschlüsse versiegeln
        </AdmButton>
      </template>
    </AppDialog>

    <AdmConfirmDialog
      :open="removing !== null"
      title="Sitzung löschen?"
      :confirm-label="impactDecisions.length ? 'Löschen und Beschlüsse aufheben' : 'Löschen'"
      :busy="store.saving"
      :disabled="!impact?.can_delete"
      :error="removing ? store.error : null"
      @close="closeRemoval"
      @confirm="removeMeeting"
    >
      <p>{{ removing?.body }} am {{ removing ? formatDate(removing.date) : '' }} wird endgültig gelöscht.</p>
      <p v-if="!impact && !store.error">Prüfe Auswirkungen …</p>
      <template v-else-if="impactDecisions.length">
        <p class="meeting__warning" role="note">
          <i class="pi pi-exclamation-triangle" aria-hidden="true"></i>
          <span>
            {{ impactDecisions.length === 1 ? 'Ein Beschluss dieser Sitzung wird' : `${impactDecisions.length} Beschlüsse dieser Sitzung werden` }}
            aufgehoben. Die Anträge sind danach wieder offen und müssen neu beschlossen werden. Wer schon über das Ergebnis
            informiert wurde, erfährt davon nicht automatisch.
          </span>
        </p>
        <ul class="meeting__impact">
          <li v-for="entry in impactDecisions" :key="`${entry.application}-${entry.outcome}`">
            <strong>{{ entry.applicant_name }}</strong>: {{ entry.outcome_label }} → {{ entry.restores_to_label }}
            <span v-if="entry.blocker" class="meeting__blocker">{{ entry.blocker }}</span>
          </li>
        </ul>
        <p v-if="!impact?.can_delete">Solange ein Antrag nicht zurückgesetzt werden kann, bleibt die Sitzung bestehen.</p>
        <p v-else>Die Aufhebung wird im Siegel jedes Antrags vermerkt; die bisherigen Siegel bleiben prüfbar.</p>
      </template>
    </AdmConfirmDialog>
  </AppPage>
</template>

<script setup lang="ts">
import AppPage from '@/components/layout/AppPage.vue'
import OverviewHeader from '@/components/layout/OverviewHeader.vue'
import { computed, onMounted, reactive, ref } from 'vue'
import AppDialog from '@/components/common/AppDialog.vue'
import AdmButton from '@/components/admissions/atoms/AdmButton.vue'
import AdmField from '@/components/admissions/atoms/AdmField.vue'
import AdmConfirmDialog from '@/components/admissions/molecules/AdmConfirmDialog.vue'
import '@/components/admissions/atoms/admInput.css'
import '@/components/admissions/atoms/admPage.css'
import { useAdmissionsStore } from '@/stores/admissions'
import { useAuthStore } from '@/stores/auth'
import { useDepartmentsStore } from '@/stores/departments'
import type { CommitteeMeeting, CommitteeMeetingInput, DecisionOutcome, MeetingDeletionImpact } from '@/types/admissions'

const store = useAdmissionsStore()
const auth = useAuthStore()
const departments = useDepartmentsStore()

const editOpen = ref(false)
const decideOpen = ref(false)
const selected = ref<CommitteeMeeting | null>(null)
const editing = ref<CommitteeMeeting | null>(null)
const removing = ref<CommitteeMeeting | null>(null)
const impact = ref<MeetingDeletionImpact | null>(null)
const chosen = ref<number[]>([])
const outcome = ref<DecisionOutcome>('approved')
const draft = reactive<CommitteeMeetingInput>(emptyDraft())

function emptyDraft(): CommitteeMeetingInput {
  return {
    department: departments.activeDepartmentId ?? departments.departments[0]?.id ?? 0,
    body: 'Jugendausschuss',
    date: new Date().toISOString().slice(0, 10),
    protocol_ref: '',
    note: ''
  }
}

function formatDate(date: string): string {
  return new Date(`${date}T00:00:00`).toLocaleDateString('de-DE')
}

const canCreate = computed(() => auth.hasPerm('admissions.add_committeemeeting'))
const canDecide = computed(() => auth.hasPerm('admissions.record_decision'))
// Decisions seal the meeting's department, date and protocol; the backend refuses changes too.
const sealedFieldsLocked = computed(() => (editing.value?.decision_count ?? 0) > 0)
const impactDecisions = computed(() => impact.value?.decisions ?? [])
const openApplications = computed(() =>
  store.applications.filter(
    (application) => application.department === selected.value?.department && ['submitted', 'deferred'].includes(application.status)
  )
)

function openCreate() {
  editing.value = null
  Object.assign(draft, emptyDraft())
  editOpen.value = true
}

function openEdit(meeting: CommitteeMeeting) {
  editing.value = meeting
  Object.assign(draft, {
    department: meeting.department,
    body: meeting.body,
    date: meeting.date,
    protocol_ref: meeting.protocol_ref,
    note: meeting.note
  })
  editOpen.value = true
}

/** Only what may still change: sealed fields are left out once the meeting has decisions. */
function editableFields(meeting: CommitteeMeeting): Partial<CommitteeMeetingInput> {
  if (meeting.decision_count === 0) return { ...draft }
  return { body: draft.body, note: draft.note }
}

async function saveMeeting() {
  try {
    if (editing.value) await store.updateMeeting(editing.value.id, editableFields(editing.value))
    else await store.createMeeting({ ...draft })
    editOpen.value = false
  } catch {
    // store.error is shown in the dialog
  }
}

async function openRemoval(meeting: CommitteeMeeting) {
  removing.value = meeting
  impact.value = null
  try {
    impact.value = await store.fetchMeetingDeletionImpact(meeting.id)
  } catch {
    // store.error is shown in the dialog
  }
}

function closeRemoval() {
  removing.value = null
  impact.value = null
  store.error = null
}

async function removeMeeting() {
  if (!removing.value) return
  try {
    await store.deleteMeeting(removing.value.id)
    closeRemoval()
  } catch {
    // store.error is shown in the dialog
  }
}

async function openDecide(meeting: CommitteeMeeting) {
  selected.value = meeting
  chosen.value = []
  await store.fetchApplications()
  decideOpen.value = true
}

async function decide() {
  if (!selected.value) return
  try {
    await store.decideInMeeting(selected.value.id, { outcome: outcome.value, applications: chosen.value })
    decideOpen.value = false
  } catch {
    // store.error is shown in the dialog
  }
}

onMounted(() => store.fetchMeetings())
</script>

<style scoped>
.meeting__list {
  margin: 0;
  padding: var(--jf-space-1);
  border: 1px solid var(--jf-color-border);
  border-radius: var(--jf-radius-md);
  max-height: 16rem;
  overflow-y: auto;
}

.meeting__hint,
.meeting__warning {
  display: flex;
  gap: var(--jf-space-1);
  margin: 0;
  padding: var(--jf-space-1) var(--jf-space-1-5);
  border-radius: var(--jf-radius-md);
  font-size: var(--jf-text-sm);
}

.meeting__hint {
  background: var(--jf-color-ground);
  color: var(--jf-color-text-muted);
}

.meeting__warning {
  background: var(--jf-color-warning-surface);
  color: var(--jf-color-text);
}

.meeting__impact {
  margin: 0;
  padding-left: var(--jf-space-2);
  max-height: 12rem;
  overflow-y: auto;
  color: var(--jf-color-text);
}

.meeting__blocker {
  display: block;
  color: var(--jf-color-danger);
}

.meeting__choice {
  display: flex;
  align-items: center;
  gap: var(--jf-space-1);
  min-height: var(--jf-touch-target, 44px);
}
</style>

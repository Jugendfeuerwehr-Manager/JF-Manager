<template>
  <section v-if="data ? data.request || data.people.some(person => person.state !== 'open') : store.error" class="staff" aria-labelledby="staff-responses-title">
    <h3 id="staff-responses-title">{{ configuration.staff_label }}</h3>
    <p v-if="store.error" class="staff__error" role="alert"><i class="pi pi-exclamation-circle" aria-hidden="true"></i>{{ store.error }}</p>
    <template v-if="data">
      <p class="staff__counts">
        <strong>{{ countsText(data.counts) }}</strong>
        <span class="staff__note">Rückmeldung bis {{ formatDeadline(data.closes_at) }} Uhr</span>
      </p>
      <div v-if="data.request && canRecord" class="staff__ask">
        <Button label="Betreuende um Rückmeldung bitten" icon="pi pi-megaphone" severity="secondary" :loading="store.asking" :disabled="data.counts.open === 0" @click="ask" />
        <span v-if="data.requested_at" class="staff__note">Zuletzt gebeten: {{ formatDeadline(data.requested_at) }} Uhr</span>
      </div>
      <p v-if="notice" role="status" class="staff__note"><i class="pi pi-check-circle" aria-hidden="true"></i>{{ notice }}</p>
      <p v-if="problem" role="alert" class="staff__error"><i class="pi pi-exclamation-circle" aria-hidden="true"></i>{{ problem }}</p>
      <p v-if="!data.people.length" class="staff__note">Der Personenkreis ist leer. Wähle in den Teilnahme-Einstellungen, wer gefragt wird.</p>
      <ul v-else class="staff__people">
        <li v-for="person in data.people" :key="person.user_id">
          <div class="staff__person">
            <span class="staff__name">{{ person.name }}</span>
            <StatusBadge v-bind="dutyStateMeta(person.state)" />
            <span v-if="details(person)" class="staff__note">{{ details(person) }}</span>
            <span v-if="person.reason_note" class="staff__note">{{ person.reason_note }}</span>
          </div>
          <div v-if="canRecord" class="staff__actions">
            <Button v-if="person.state !== 'yes'" label="Zusage" icon="pi pi-check" size="small" severity="secondary" :aria-label="`Zusage von ${person.name} erfassen`" :loading="store.busyUser === person.user_id" :disabled="store.busyUser !== null" @click="record(person, 'yes')" />
            <Button v-if="person.state !== 'no'" label="Absage" icon="pi pi-times" size="small" severity="secondary" outlined :aria-label="`Absage von ${person.name} erfassen`" :disabled="store.busyUser !== null" @click="openDecline(person)" />
          </div>
        </li>
      </ul>
    </template>

    <Dialog v-model:visible="declining" modal header="Absage erfassen" :style="{ width: '28rem', maxWidth: 'calc(100vw - 24px)' }">
      <div v-if="target" class="staff__dialog">
        <p>{{ target.name }} kommt nicht.</p>
        <label for="staff-reason">Grund (optional)</label>
        <select id="staff-reason" v-model="reason" class="staff__input">
          <option v-for="option in REASON_OPTIONS" :key="option.value" :value="option.value">{{ option.label }}</option>
        </select>
      </div>
      <template #footer>
        <Button label="Abbrechen" severity="secondary" text @click="declining = false" />
        <Button label="Absage erfassen" icon="pi pi-check" :loading="store.busyUser !== null" @click="confirmDecline" />
      </template>
    </Dialog>
  </section>
</template>

<script setup lang="ts">
/** Answers of the staff above the registrations of the members (issue #57). */
import { computed, ref, watch } from 'vue'
import Button from 'primevue/button'
import Dialog from 'primevue/dialog'
import type { ReasonCategory } from '@/api/participation'
import StatusBadge from '@/components/common/StatusBadge.vue'
import { useStaffResponsesStore } from '@/stores/staffResponses'
import type { DutyAnswer, StaffResponsePerson } from '@/types/duties'
import { countsText, dutyReasonLabel, dutyStateMeta } from '@/utils/duties'
import { formatDeadline } from '@/utils/portalSessions'
import { REASON_OPTIONS } from './registrationLabels'
import { useClientConfiguration } from '@/composables/useClientConfiguration'

const { configuration } = useClientConfiguration()

const props = defineProps<{ sessionId: number, status: string | null }>()
const store = useStaffResponsesStore()
const data = computed(() => (store.sessionId === props.sessionId ? store.data : null))
const canRecord = computed(() => !!data.value?.can_manage && props.status === 'published')

const notice = ref<string | null>(null)
const problem = ref<string | null>(null)
const declining = ref(false)
const target = ref<StaffResponsePerson | null>(null)
const reason = ref<ReasonCategory>('')

watch(() => props.sessionId, (id) => {
  notice.value = null
  problem.value = null
  void store.load(id)
}, { immediate: true })

function details(person: StaffResponsePerson): string {
  return [
    dutyReasonLabel(person.reason_category),
    person.late ? 'nach Frist' : '',
    person.source === 'staff' ? 'von anderen erfasst' : '',
  ].filter(Boolean).join(' · ')
}

async function record(person: StaffResponsePerson, state: DutyAnswer, category: ReasonCategory = '') {
  notice.value = null
  problem.value = await store.record(person, state, { category })
}

function openDecline(person: StaffResponsePerson) {
  target.value = person
  reason.value = ''
  declining.value = true
}
async function confirmDecline() {
  if (!target.value) return
  await record(target.value, 'no', reason.value)
  declining.value = false
}

async function ask() {
  notice.value = null
  const { result, message } = await store.ask()
  problem.value = message ?? null
  if (!result) return
  notice.value = `${result.asked === 1 ? 'Eine Person wurde' : `${result.asked} Personen wurden`} um Rückmeldung gebeten.`
}
</script>

<style scoped>
.staff { display: grid; gap: var(--jf-space-1); padding: var(--jf-space-1-5); border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-md); }
.staff p { margin: 0; }
h3 { margin: 0; font-size: var(--jf-text-md); }
.staff__counts, .staff__ask, .staff__person { display: flex; flex-wrap: wrap; align-items: center; gap: var(--jf-space-0-5) var(--jf-space-1-5); }
.staff__person { flex: 1 1 14rem; min-width: 0; }
.staff__note { color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); overflow-wrap: anywhere; }
.staff__note i, .staff__error i { margin-right: var(--jf-space-0-5); }
.staff__error { color: var(--p-red-600); }
.app-dark .staff__error { color: var(--p-red-300); }
.staff__people { margin: 0; padding: 0; list-style: none; }
.staff__people li { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: var(--jf-space-1); padding: var(--jf-space-1) 0; border-top: 1px solid var(--jf-color-border); }
.staff__name { font-weight: var(--jf-weight-semibold); overflow-wrap: anywhere; }
.staff__actions { display: flex; gap: var(--jf-space-1); }
.staff__dialog { display: grid; gap: var(--jf-space-1); }
.staff__input { min-height: var(--jf-touch-target); padding: 0 var(--jf-space-1-5); border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-sm); background: var(--jf-color-card); color: var(--jf-color-text); font: inherit; }
</style>

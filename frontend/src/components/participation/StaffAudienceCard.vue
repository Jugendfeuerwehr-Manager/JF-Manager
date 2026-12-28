<template>
  <SettingsSection v-if="store.draft && store.config" id="staff" :title="configuration.staff_label" :summary="summary" :disabled="readonly" :invalid="!!(audienceError || store.fieldErrors.staff_response_closes_at || store.fieldErrors.restricted)">
    <div class="part-grid">
      <div class="part-field">
        <label for="part-staff-request">Um Zu- oder Absage bitten</label>
        <select id="part-staff-request" v-model="request" class="part-input">
          <option value="default">Wie Abteilung ({{ store.config.defaults.staff_request ? 'ja' : 'nein' }})</option>
          <option value="yes">Ja</option>
          <option value="no">Nein</option>
        </select>
      </div>
      <div class="part-field">
        <label for="part-staff-deadline">Rückmeldefrist</label>
        <input id="part-staff-deadline" type="datetime-local" class="part-input" :disabled="!asks" :value="deadline" aria-describedby="part-staff-deadline-hint" @change="setDeadline">
        <span id="part-staff-deadline-hint" class="part-hint">
          {{ store.draft.staff_response_closes_at ? 'Eigene Frist' : `Standard: ${hoursLabel(store.config.defaults.staff_response_offset_h)} vor Beginn` }}
          <Button v-if="store.draft.staff_response_closes_at && !readonly" label="Auf Standard zurücksetzen" size="small" text @click="store.draft.staff_response_closes_at = null" />
        </span>
        <span v-if="store.fieldErrors.staff_response_closes_at" class="part-error" role="alert"><i class="pi pi-exclamation-circle" aria-hidden="true"></i>{{ store.fieldErrors.staff_response_closes_at }}</span>
      </div>
    </div>
    <p class="part-hint">Die Frist ist weich: Spätere Antworten sind bis Dienstbeginn möglich und werden als verspätet markiert.</p>

    <AudiencePicker v-if="!readonly" v-model="selection" :department="department" uid="part-staff" />
    <p v-else class="part-hint">{{ readonlySelection }}</p>
    <span v-if="audienceError" class="part-error" role="alert"><i class="pi pi-exclamation-circle" aria-hidden="true"></i>{{ audienceError }}</span>

    <div>
      <label class="part-check"><input v-model="store.draft.restricted" type="checkbox" aria-describedby="part-restricted-hint">Nur ausgewählte Betreuende sehen diesen Dienst</label>
      <p id="part-restricted-hint" class="part-hint">
        Für andere ist er auch in Kalender, Dienstbuch und Portal unsichtbar. Alle, die in der Abteilung Dienste planen, sehen ihn weiterhin, auch Jugendleiterinnen und Jugendleiter mit diesem Recht.
      </p>
      <span v-if="store.fieldErrors.restricted" class="part-error" role="alert"><i class="pi pi-exclamation-circle" aria-hidden="true"></i>{{ store.fieldErrors.restricted }}</span>
    </div>
  </SettingsSection>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import Button from 'primevue/button'
import AudiencePicker from './AudiencePicker.vue'
import SettingsSection from './SettingsSection.vue'
import { useParticipationStore } from '@/stores/participation'
import type { AudienceSelection } from '@/types/staffAudience'
import { toDateTimeLocal } from '@/utils/dateParsing'
import { hoursLabel } from '@/utils/duties'
import { formatDeadline } from '@/utils/portalSessions'
import { useClientConfiguration } from '@/composables/useClientConfiguration'

const { configuration } = useClientConfiguration()

defineProps<{ department: number, readonly?: boolean }>()
const store = useParticipationStore()

type Request = 'default' | 'yes' | 'no'
const request = computed<Request>({
  get() {
    const own = store.draft?.staff_request ?? null
    if (own === null) return 'default'
    return own ? 'yes' : 'no'
  },
  set(value) {
    if (store.draft) store.draft.staff_request = value === 'default' ? null : value === 'yes'
  },
})
const asks = computed(() => store.draft?.staff_request ?? store.config?.defaults.staff_request ?? false)

const deadline = computed(() => {
  const own = store.draft?.staff_response_closes_at
  return toDateTimeLocal(own ?? store.config?.effective.staff_response_closes_at)
})
function setDeadline(event: Event) {
  if (!store.draft) return
  const value = (event.target as HTMLInputElement).value
  store.draft.staff_response_closes_at = value ? new Date(value).toISOString() : null
}

const summary = computed(() => [
  asks.value ? `Antwort bis ${formatDeadline(store.draft?.staff_response_closes_at ?? store.config?.effective.staff_response_closes_at ?? null)}` : 'Werden nicht gefragt',
  store.draft?.restricted ? 'nur Ausgewählte sehen die Übung' : '',
].filter(Boolean).join(' · '))

const selection = computed<AudienceSelection>({
  get: () => ({ circles: store.draft?.staff_circles ?? [], users: store.draft?.staff_users ?? [] }),
  set(value) {
    if (!store.draft) return
    // Sorted like the server answers, so that choosing and unchoosing leaves no change behind.
    store.draft.staff_circles = [...value.circles].sort((a, b) => a - b)
    store.draft.staff_users = [...value.users].sort((a, b) => a - b)
  },
})
const readonlySelection = computed(() => {
  const { circles, users } = selection.value
  if (!circles.length && !users.length) return 'Gefragt wird der Standardkreis der Abteilung.'
  return `Ausgewählt: ${circles.length === 1 ? '1 Personenkreis' : `${circles.length} Personenkreise`}, ${users.length === 1 ? '1 einzelne Person' : `${users.length} einzelne Personen`}.`
})
const audienceError = computed(() => store.fieldErrors.staff_users ?? store.fieldErrors.staff_circles ?? null)
</script>

<style scoped src="./participationCards.css"></style>

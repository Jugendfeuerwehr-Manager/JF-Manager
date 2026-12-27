<template>
  <SettingsCategoryCard
    v-if="!store.forbidden"
    title="Teilnahme und Erinnerungen"
    description="Standards für neue und bestehende Dienste. Jeder Dienst kann eigene Werte bekommen."
    icon="pi pi-bell"
  >
    <StateView v-if="!overview && !store.defaultsError" kind="loading" />
    <StateView v-else-if="!overview" kind="error" :message="store.defaultsError ?? undefined" @retry="store.fetchDefaults()" />
    <form v-else ref="form" class="defaults" @submit.prevent="save">
      <Message v-if="store.saveError && touched" severity="error" :closable="false">{{ store.saveError }}</Message>
      <div class="part-field defaults__scope">
        <label for="defaults-scope">Gilt für</label>
        <select id="defaults-scope" v-model="target" class="part-input" :disabled="dirty">
          <option value="org">Organisation (Standard für alle)</option>
          <option v-for="row in overview.departments" :key="row.id" :value="row.id">{{ row.name }}</option>
        </select>
        <span v-if="dirty" class="part-hint">Erst speichern oder verwerfen, dann wechseln.</span>
      </div>
      <label v-if="target !== 'org'" class="part-check"><input v-model="own" type="checkbox">Eigene Werte für diese Abteilung</label>
      <p v-if="!editable" class="part-hint"><i class="pi pi-lock" aria-hidden="true"></i>{{ target === 'org' ? 'Den Standard der Organisation ändert nur die Organisationsverwaltung.' : 'Es gelten die Werte der Organisation.' }}</p>

      <fieldset v-if="values" class="defaults__block" :disabled="!editable">
        <legend>Rückmeldung der Betreuenden</legend>
        <label class="part-check"><input v-model="values.staff_request" type="checkbox">Betreuende um Zu- oder Absage bitten</label>
        <p class="part-hint">Beim Einschalten werden auch bereits veröffentlichte Dienste zur Rückmeldung angeboten.</p>
        <label class="part-check"><input v-model="values.decline_reason_required" type="checkbox">Absagen brauchen einen Grund</label>
        <div class="part-grid">
          <div class="part-field">
            <label for="defaults-staff-offset">Rückmeldefrist (Stunden vor Beginn)</label>
            <input id="defaults-staff-offset" v-model.number="values.staff_response_offset_h" type="number" min="0" max="2160" required class="part-input">
          </div>
        </div>
      </fieldset>

      <fieldset v-if="values" class="defaults__block" :disabled="!editable">
        <legend>Erinnerungen</legend>
        <p class="part-hint">Per Push und E-Mail, so wie jede Person es in ihrem Profil eingestellt hat. Mehrere Zeitpunkte ergeben eine tägliche Erinnerung.</p>
        <div class="part-grid">
          <ReminderTimes v-model="values.reminders_open" uid="defaults-open" label="Ohne Rückmeldung" before="vor der Frist" :disabled="!editable" />
          <ReminderTimes v-model="values.reminders_start" uid="defaults-start" label="Zugesagt" before="vor Beginn" :disabled="!editable" />
        </div>
        <div class="part-grid">
          <div class="part-field"><label for="defaults-quiet-from">Nachtruhe ab</label><input id="defaults-quiet-from" v-model="values.quiet_from" type="time" required class="part-input"></div>
          <div class="part-field"><label for="defaults-quiet-until">Nachtruhe bis</label><input id="defaults-quiet-until" v-model="values.quiet_until" type="time" required class="part-input"></div>
        </div>
        <p class="part-hint">Fällt eine Erinnerung in die Nachtruhe, kommt sie am Abend davor.</p>
      </fieldset>

      <fieldset v-if="values" class="defaults__block" :disabled="!editable">
        <legend>Meldungen der Mitglieder</legend>
        <div class="part-grid">
          <div class="part-field">
            <label for="defaults-mode">Teilnahmemodus</label>
            <select id="defaults-mode" v-model="values.mode" class="part-input">
              <option value="opt_out">Abmeldung</option><option value="opt_in">Anmeldung</option><option value="assignment">Zuteilung</option>
            </select>
          </div>
          <div class="part-field">
            <label for="defaults-waitlist">Nachrücken von der Warteliste</label>
            <select id="defaults-waitlist" v-model="values.waitlist_mode" class="part-input">
              <option value="auto">Automatisch</option><option value="manual">Durch Verantwortliche</option>
            </select>
          </div>
          <div v-for="field in OFFSETS" :key="field.key" class="part-field">
            <label :for="`defaults-${field.key}`">{{ field.label }}</label>
            <input :id="`defaults-${field.key}`" v-model.number="values[field.key]" type="number" min="0" max="2160" required class="part-input">
          </div>
        </div>
      </fieldset>

      <div v-if="saved && !dirty" class="defaults__actions">
        <span class="defaults__saved" role="status"><i class="pi pi-check" aria-hidden="true"></i> Gespeichert</span>
      </div>
    </form>
  </SettingsCategoryCard>
</template>

<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import Message from 'primevue/message'
import { useSettingsForm } from '@/composables/useSettingsForms'
import StateView from '@/components/common/StateView.vue'
import ReminderTimes from '@/components/participation/ReminderTimes.vue'
import SettingsCategoryCard from '../atoms/SettingsCategoryCard.vue'
import { useStaffAudienceStore } from '@/stores/staffAudience'
import type { DefaultsTarget, ParticipationDefaultValues } from '@/types/staffAudience'

const OFFSETS = [
  { key: 'registration_offset_h', label: 'Anmeldeschluss (Stunden vor Beginn)' },
  { key: 'cancellation_offset_h', label: 'Abmeldeschluss (Stunden vor Beginn)' },
  { key: 'urgent_notice_h', label: 'Kurzfristige Absage sofort melden (Stunden vor Beginn)' },
] as const

const store = useStaffAudienceStore()
const overview = computed(() => store.defaults)
const target = ref<DefaultsTarget>('org')
const own = ref(true)
const values = ref<ParticipationDefaultValues | null>(null)
const saved = ref(false)
const touched = ref(false)

const row = computed(() => {
  if (!overview.value) return null
  if (target.value === 'org') return overview.value.organization
  return overview.value.departments.find(item => item.id === target.value) ?? null
})
const editable = computed(() => !!row.value?.editable && (target.value === 'org' || own.value))
const dirty = computed(() => {
  if (!row.value || !values.value) return false
  if (target.value !== 'org' && own.value !== row.value.own) return true
  return editable.value && JSON.stringify(values.value) !== JSON.stringify(row.value.effective)
})

function reset() {
  if (!row.value) return
  own.value = target.value === 'org' || row.value.own
  values.value = JSON.parse(JSON.stringify(row.value.effective)) as ParticipationDefaultValues
  touched.value = false
}
watch(row, reset)
watch(target, () => { saved.value = false })
// Back to "wie Organisation": show what will apply again.
watch(own, (value) => {
  if (value || target.value === 'org' || !overview.value) return
  values.value = JSON.parse(JSON.stringify(overview.value.organization.effective)) as ParticipationDefaultValues
})
onMounted(async () => {
  await store.fetchDefaults()
  // Department planners start with their own department.
  const first = overview.value?.departments[0]
  if (first && !overview.value?.organization.editable) target.value = first.id
  reset()
})

const form = ref<HTMLFormElement | null>(null)
useSettingsForm({ title: 'Teilnahme und Erinnerungen', dirty: () => dirty.value, saving: () => store.saving, form, reset })

async function save() {
  if (!values.value || !dirty.value) return
  touched.value = true
  saved.value = await store.saveDefaults(target.value, target.value === 'org' || own.value ? values.value : null)
}
</script>

<style scoped src="../../participation/participationCards.css"></style>
<style scoped>
.defaults { display: grid; gap: var(--jf-space-3); }
.defaults__scope { max-width: 26rem; }
.defaults__block { display: grid; gap: var(--jf-space-1-5); margin: 0; padding: var(--jf-space-2) 0 0; border: 0; border-top: 1px solid var(--jf-color-border); min-width: 0; }
.defaults__block > legend { float: left; width: 100%; padding: 0; font-weight: var(--jf-weight-bold); }
.defaults__actions { display: flex; flex-wrap: wrap; align-items: center; justify-content: flex-end; gap: var(--jf-space-1); }
.defaults__saved { margin-right: auto; color: var(--jf-color-success); font-size: var(--jf-text-sm); }
</style>

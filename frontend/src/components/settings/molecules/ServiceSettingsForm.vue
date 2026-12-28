<template>
  <SettingsCategoryCard title="Übliche Zeiten" description="Vorbelegung für neue Dienste. Dazu, was Betreuende außerhalb der App sehen." icon="pi pi-calendar">
    <form ref="form" @submit.prevent="handleSubmit">
      <SettingsRow label="Beginn" field-id="service_start_time" compact>
        <input id="service_start_time" v-model="formData.service_start_time" type="time" class="time-input" :disabled="!canEdit" />
      </SettingsRow>
      <SettingsRow label="Ende" field-id="service_end_time" compact>
        <input id="service_end_time" v-model="formData.service_end_time" type="time" class="time-input" :disabled="!canEdit" />
      </SettingsRow>
      <SettingsCheckbox
        v-model="formData.push_show_title"
        label="Titel in Push-Mitteilungen zeigen"
        field-id="push_show_title"
        help-text="Die Mitteilung erscheint auch auf dem Sperrbildschirm. Ohne Titel nennt sie nur Datum und Uhrzeit. Namen stehen nie darin."
        :disabled="!canEdit"
      />
      <SettingsCheckbox
        v-model="formData.calendar_feed"
        label="Kalender-Abo erlauben"
        field-id="calendar_feed"
        help-text="Betreuende können ihre eigenen Dienste über eine geheime Adresse in einer Kalender-App abonnieren. Die Adresse funktioniert ohne Anmeldung; Namen und Absagegründe stehen nie darin. Ausschalten sperrt sofort alle bestehenden Abos."
        :disabled="!canEdit"
      />
      <SettingsCheckbox
        v-model="formData.qualification_reminders"
        label="An ablaufende Nachweise erinnern"
        field-id="qualification_reminders"
        help-text="Personen mit Zugang bekommen 90 und 30 Tage vor Ablauf eine Mitteilung. Eltern bekommen sie für ihr Kind nur bei nicht medizinischen Nachweisen."
        :disabled="!canEdit"
      />
      <template v-if="moduleEnabled('operations')">
        <SettingsCheckbox
          v-model="formData.cross_department_crew"
          label="Besatzung aus allen Einsatzabteilungen"
          field-id="cross_department_crew"
          help-text="Im Fahrzeugbericht lassen sich auch Namen anderer Einsatzabteilungen auswählen. Mitglieder aus Jugend- und Kinderabteilungen erscheinen dort nie."
          :disabled="!canEdit"
        />
        <SettingsRow
          label="Einsatzbestätigung: Aufschlag"
          field-id="confirmation_extra_minutes"
          help-text="Zeit nach dem Einsatzende für Duschen, Umziehen und Heimweg. Beim Erstellen lässt sie sich ändern."
        >
          <InputNumber
            v-model="formData.confirmation_extra_minutes" input-id="confirmation_extra_minutes" :min="0" :max="1440" suffix=" Minuten"
            :disabled="!canEdit" aria-describedby="confirmation_extra_minutes-help"
          />
        </SettingsRow>
      </template>
    </form>

    <template #footer v-if="errorMessage">
      <Message v-if="errorMessage" severity="error" :closable="true" @close="errorMessage = ''">{{ errorMessage }}</Message>
    </template>
  </SettingsCategoryCard>
</template>

<script setup lang="ts">
import { ref, reactive, computed, watch } from 'vue'
import InputNumber from 'primevue/inputnumber'
import Message from 'primevue/message'
import SettingsCheckbox from '../atoms/SettingsCheckbox.vue'
import SettingsRow from '../atoms/SettingsRow.vue'
import SettingsCategoryCard from '../atoms/SettingsCategoryCard.vue'
import { moduleEnabled } from '@/composables/useClientConfiguration'
import type { ServiceSettings } from '@/types/settings'
import { useSettingsForm } from '@/composables/useSettingsForms'

interface Props {
  settings: ServiceSettings | null
  canEdit: boolean
  saving?: boolean
}

interface Emits {
  (e: 'save', data: Partial<ServiceSettings>): void
}

const props = withDefaults(defineProps<Props>(), {
  saving: false
})
const emit = defineEmits<Emits>()

const formData = reactive<{
  service_start_time: string
  service_end_time: string
  push_show_title: boolean
  calendar_feed: boolean
  cross_department_crew: boolean
  confirmation_extra_minutes: number
  qualification_reminders: boolean
}>({
  service_start_time: '',
  service_end_time: '',
  push_show_title: true,
  calendar_feed: false,
  cross_department_crew: false,
  confirmation_extra_minutes: 60,
  qualification_reminders: false,
})

const originalData = ref<ServiceSettings | null>(null)
const errorMessage = ref('')

watch(() => props.settings, (newSettings) => {
  if (newSettings) {
    formData.service_start_time = newSettings.service_start_time
    formData.service_end_time = newSettings.service_end_time
    formData.push_show_title = newSettings.push_show_title
    formData.calendar_feed = newSettings.calendar_feed
    formData.cross_department_crew = newSettings.cross_department_crew
    formData.confirmation_extra_minutes = newSettings.confirmation_extra_minutes
    formData.qualification_reminders = newSettings.qualification_reminders
    originalData.value = { ...newSettings }
  }
}, { immediate: true })

const hasChanges = computed(() => {
  if (!originalData.value) return false
  const currentStart = formData.service_start_time
  const currentEnd = formData.service_end_time
  return (
    currentStart !== originalData.value.service_start_time ||
    currentEnd !== originalData.value.service_end_time ||
    formData.push_show_title !== originalData.value.push_show_title ||
    formData.calendar_feed !== originalData.value.calendar_feed ||
    formData.cross_department_crew !== originalData.value.cross_department_crew ||
    formData.confirmation_extra_minutes !== originalData.value.confirmation_extra_minutes ||
    formData.qualification_reminders !== originalData.value.qualification_reminders
  )
})

function handleSubmit() {
  // Validate times
  if (formData.service_start_time && formData.service_end_time) {
    if (formData.service_start_time >= formData.service_end_time) {
      errorMessage.value = 'Die Startzeit muss vor der Endzeit liegen'
      return
    }
  }

  const changes: Partial<ServiceSettings> = {}
  const currentStart = formData.service_start_time
  const currentEnd = formData.service_end_time
  
  if (currentStart !== originalData.value?.service_start_time) {
    changes.service_start_time = currentStart
  }
  if (currentEnd !== originalData.value?.service_end_time) {
    changes.service_end_time = currentEnd
  }
  if (formData.push_show_title !== originalData.value?.push_show_title) {
    changes.push_show_title = formData.push_show_title
  }
  if (formData.calendar_feed !== originalData.value?.calendar_feed) {
    changes.calendar_feed = formData.calendar_feed
  }
  if (formData.cross_department_crew !== originalData.value?.cross_department_crew) {
    changes.cross_department_crew = formData.cross_department_crew
  }
  if (formData.confirmation_extra_minutes !== originalData.value?.confirmation_extra_minutes) {
    changes.confirmation_extra_minutes = formData.confirmation_extra_minutes ?? 0
  }
  if (formData.qualification_reminders !== originalData.value?.qualification_reminders) {
    changes.qualification_reminders = formData.qualification_reminders
  }
  
  if (Object.keys(changes).length > 0) {
    emit('save', changes)
    errorMessage.value = ''
  }
}

function handleCancel() {
  if (originalData.value) {
    formData.service_start_time = originalData.value.service_start_time
    formData.service_end_time = originalData.value.service_end_time
    formData.push_show_title = originalData.value.push_show_title
    formData.calendar_feed = originalData.value.calendar_feed
    formData.cross_department_crew = originalData.value.cross_department_crew
    formData.confirmation_extra_minutes = originalData.value.confirmation_extra_minutes
    formData.qualification_reminders = originalData.value.qualification_reminders
  }
  errorMessage.value = ''
}

const form = ref<HTMLFormElement | null>(null)
useSettingsForm({ title: 'Dienste', dirty: () => props.canEdit && hasChanges.value, saving: () => props.saving, form, reset: handleCancel })
</script>

<style scoped>
.time-input { min-height: var(--jf-touch-target); min-width: 7.5rem; padding: 0 var(--jf-space-1-5); border: 1px solid var(--p-form-field-border-color); border-radius: var(--jf-radius-md); background: var(--p-form-field-background); color: var(--jf-color-text); font: inherit; }
.time-input:focus-visible { outline: var(--jf-focus-ring); outline-offset: 1px; }
.time-input:disabled { color: var(--jf-color-text-muted); }
</style>

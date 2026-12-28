<template>
  <SettingsCategoryCard
    title="Dienst Einstellungen"
    description="Standard-Dienstzeiten und -einstellungen"
    icon="pi pi-calendar"
  >
    <form @submit.prevent="handleSubmit">
      <div class="grid">
        <div class="col-12 md:col-6">
          <div class="field">
            <label for="service_start_time" class="block mb-2">Standard Start Zeit</label>
            <Calendar
              id="service_start_time"
              v-model="formData.service_start_time"
              :timeOnly="true"
              :disabled="!canEdit"
              updateModelType="replace"
              class="w-full"
            />
            <small class="text-color-secondary">Standard-Startzeit für neue Dienste</small>
          </div>
        </div>
        <div class="col-12 md:col-6">
            <label for="service_end_time" class="block mb-2">Standard Ende Zeit</label>
            <Calendar
              id="service_end_time"
              v-model="formData.service_end_time"
              :timeOnly="true"
              :disabled="!canEdit"
              updateModelType="replace"
              class="w-full"
            />
            <small class="text-color-secondary">Standard-Endzeit für neue Dienste</small>
        </div>
        <div class="col-12">
          <div class="flex align-items-start gap-3">
            <ToggleSwitch
              inputId="push_show_title"
              v-model="formData.push_show_title"
              :disabled="!canEdit"
              aria-describedby="push_show_title_help"
            />
            <div>
              <label for="push_show_title" class="block mb-1">Titel in Push-Mitteilungen zeigen</label>
              <small id="push_show_title_help" class="text-color-secondary">
                Die Mitteilung erscheint auch auf dem Sperrbildschirm. Ohne Titel nennt sie nur Datum und Uhrzeit.
                Namen stehen nie darin.
              </small>
            </div>
          </div>
        </div>
        <div class="col-12">
          <div class="flex align-items-start gap-3">
            <ToggleSwitch
              inputId="calendar_feed"
              v-model="formData.calendar_feed"
              :disabled="!canEdit"
              aria-describedby="calendar_feed_help"
            />
            <div>
              <label for="calendar_feed" class="block mb-1">Kalender-Abo erlauben</label>
              <small id="calendar_feed_help" class="text-color-secondary">
                Betreuende können ihre eigenen Dienste über eine geheime Adresse in einer Kalender-App abonnieren.
                Die Adresse funktioniert ohne Anmeldung; Namen und Absagegründe stehen nie darin.
                Ausschalten sperrt sofort alle bestehenden Abos.
              </small>
            </div>
          </div>
        </div>
        <div class="col-12">
          <div class="flex align-items-start gap-3">
            <ToggleSwitch
              inputId="qualification_reminders"
              v-model="formData.qualification_reminders"
              :disabled="!canEdit"
              aria-describedby="qualification_reminders_help"
            />
            <div>
              <label for="qualification_reminders" class="block mb-1">An ablaufende Nachweise erinnern</label>
              <small id="qualification_reminders_help" class="text-color-secondary">
                Personen mit Zugang bekommen 90 und 30 Tage vor Ablauf eine Mitteilung.
                Eltern bekommen sie für ihr Kind nur bei nicht medizinischen Nachweisen.
              </small>
            </div>
          </div>
        </div>
        <div v-if="moduleEnabled('operations')" class="col-12">
          <div class="flex align-items-start gap-3">
            <ToggleSwitch
              inputId="cross_department_crew"
              v-model="formData.cross_department_crew"
              :disabled="!canEdit"
              aria-describedby="cross_department_crew_help"
            />
            <div>
              <label for="cross_department_crew" class="block mb-1">Besatzung aus allen Einsatzabteilungen</label>
              <small id="cross_department_crew_help" class="text-color-secondary">
                Im Fahrzeugbericht lassen sich auch Namen anderer Einsatzabteilungen auswählen.
                Mitglieder aus Jugend- und Kinderabteilungen erscheinen dort nie.
              </small>
            </div>
          </div>
        </div>
        <div v-if="moduleEnabled('operations')" class="col-12 md:col-6">
          <label for="confirmation_extra_minutes" class="block mb-2">Einsatzbestätigung: Aufschlag</label>
          <InputNumber
            v-model="formData.confirmation_extra_minutes" inputId="confirmation_extra_minutes" :min="0" :max="1440" suffix=" Minuten"
            :disabled="!canEdit" class="w-full" aria-describedby="confirmation_extra_minutes_help"
          />
          <small id="confirmation_extra_minutes_help" class="text-color-secondary">
            Zeit nach dem Einsatzende für Duschen, Umziehen und Heimweg. Beim Erstellen lässt sie sich ändern.
          </small>
        </div>
      </div>

      <div class="flex justify-content-end gap-2 mt-4">
        <Button
          label="Abbrechen"
          severity="secondary"
          @click="handleCancel"
          :disabled="!hasChanges"
        />
        <Button
          label="Speichern"
          type="submit"
          :loading="saving"
          :disabled="!canEdit || !hasChanges"
        />
      </div>
    </form>

    <template #footer v-if="successMessage || errorMessage">
      <Message v-if="successMessage" severity="success" :closable="false">{{ successMessage }}</Message>
      <Message v-if="errorMessage" severity="error" :closable="true" @close="errorMessage = ''">{{ errorMessage }}</Message>
    </template>
  </SettingsCategoryCard>
</template>

<script setup lang="ts">
import { ref, reactive, computed, watch } from 'vue'
import Button from 'primevue/button'
import InputNumber from 'primevue/inputnumber'
import Message from 'primevue/message'
import Calendar from 'primevue/calendar'
import ToggleSwitch from 'primevue/toggleswitch'
import SettingsCategoryCard from '../atoms/SettingsCategoryCard.vue'
import { moduleEnabled } from '@/composables/useClientConfiguration'
import type { ServiceSettings } from '@/types/settings'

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
  service_start_time: Date | null
  service_end_time: Date | null
  push_show_title: boolean
  calendar_feed: boolean
  cross_department_crew: boolean
  confirmation_extra_minutes: number
  qualification_reminders: boolean
}>({
  service_start_time: null,
  service_end_time: null,
  push_show_title: true,
  calendar_feed: false,
  cross_department_crew: false,
  confirmation_extra_minutes: 60,
  qualification_reminders: false,
})

const originalData = ref<ServiceSettings | null>(null)
const successMessage = ref('')
const errorMessage = ref('')

// Helper to parse time string "HH:MM" to Date
function parseTime(timeStr: string): Date | null {
  if (!timeStr) return null
  const parts = timeStr.split(':')
  if (parts.length !== 2 || !parts[0] || !parts[1]) return null
  const hours = parseInt(parts[0], 10)
  const minutes = parseInt(parts[1], 10)
  if (isNaN(hours) || isNaN(minutes)) return null
  const date = new Date()
  date.setHours(hours, minutes, 0, 0)
  return date
}

// Helper to format Date to "HH:MM"
function formatTime(date: Date | null): string {
  if (!date) return ''
  const hours = date.getHours().toString().padStart(2, '0')
  const minutes = date.getMinutes().toString().padStart(2, '0')
  return `${hours}:${minutes}`
}

watch(() => props.settings, (newSettings) => {
  if (newSettings) {
    formData.service_start_time = parseTime(newSettings.service_start_time)
    formData.service_end_time = parseTime(newSettings.service_end_time)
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
  const currentStart = formatTime(formData.service_start_time)
  const currentEnd = formatTime(formData.service_end_time)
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
  const currentStart = formatTime(formData.service_start_time)
  const currentEnd = formatTime(formData.service_end_time)
  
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
    formData.service_start_time = parseTime(originalData.value.service_start_time)
    formData.service_end_time = parseTime(originalData.value.service_end_time)
    formData.push_show_title = originalData.value.push_show_title
    formData.calendar_feed = originalData.value.calendar_feed
    formData.cross_department_crew = originalData.value.cross_department_crew
    formData.confirmation_extra_minutes = originalData.value.confirmation_extra_minutes
    formData.qualification_reminders = originalData.value.qualification_reminders
  }
  errorMessage.value = ''
}
</script>

<template>
  <SettingsSection v-if="store.draft && store.config" id="reminders" title="Erinnerungen" :summary="summary" :disabled="readonly" :invalid="!!store.fieldErrors.reminders">
    <div class="reminder-choice">
      <label class="part-check"><input type="radio" name="reminder-mode" :checked="!own" @change="setOwn(false)">Wie Abteilung</label>
      <label class="part-check"><input type="radio" name="reminder-mode" :checked="own" @change="setOwn(true)">Eigene Zeitpunkte</label>
    </div>
    <div v-if="store.draft.reminders" class="part-grid">
      <ReminderTimes v-model="store.draft.reminders.open" uid="part-reminders-open" label="Ohne Rückmeldung" before="vor der Frist" :disabled="readonly" hint="Betreuende und Mitglieder, deren Antwort fehlt." />
      <ReminderTimes v-model="store.draft.reminders.start" uid="part-reminders-start" label="Zugesagt" before="vor Beginn" :disabled="readonly" hint="Alle, die kommen." />
    </div>
    <p v-else class="part-hint">
      Ohne Rückmeldung: {{ remindersText(store.config.defaults.reminders_open, 'vor der Frist') }}. Zugesagt: {{ remindersText(store.config.defaults.reminders_start, 'vor Beginn') }}.
    </p>
    <p v-if="store.draft.mode === 'opt_out'" class="part-hint">
      <i class="pi pi-info-circle" aria-hidden="true"></i>Im Modus „Abmeldung“ gelten Mitglieder als erwartet. Sie erhalten nur die zweite Reihe, mit Abmeldeschluss.
    </p>
    <p class="part-hint">In der Nachtruhe wird nicht erinnert, sondern am Abend davor.</p>
    <span v-if="store.fieldErrors.reminders" class="part-error" role="alert"><i class="pi pi-exclamation-circle" aria-hidden="true"></i>{{ store.fieldErrors.reminders }}</span>
  </SettingsSection>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import ReminderTimes from './ReminderTimes.vue'
import SettingsSection from './SettingsSection.vue'
import { remindersSummary } from './participationSummary'
import { useParticipationStore } from '@/stores/participation'
import { remindersText } from '@/utils/duties'

defineProps<{ readonly?: boolean }>()
const store = useParticipationStore()
const own = computed(() => !!store.draft?.reminders)
const summary = computed(() => {
  const defaults = store.config?.defaults
  const { open, start } = store.draft?.reminders ?? { open: defaults?.reminders_open ?? [], start: defaults?.reminders_start ?? [] }
  return `${own.value ? '' : 'Wie Abteilung: '}${remindersSummary(open, start)}`
})

/** Own times start from those of the department. */
function setOwn(value: boolean) {
  if (!store.draft || !store.config) return
  const { reminders_open: open, reminders_start: start } = store.config.defaults
  store.draft.reminders = value ? { open: [...open], start: [...start] } : null
}
</script>

<style scoped src="./participationCards.css"></style>
<style scoped>
.reminder-choice { display: flex; flex-wrap: wrap; gap: 0 var(--jf-space-3); }
</style>

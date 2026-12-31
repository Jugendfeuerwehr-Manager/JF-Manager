<template>
  <!-- Closing removes the content and with it an address that was just shown. -->
  <AppDialog v-model:visible="visible" header="Kalender-Link der Abteilung" :style="{ width: '40rem', maxWidth: 'calc(100vw - 24px)' }">
    <div class="department-calendar">
      <p class="hint">
        Für Systeme, die einen Kalender per ICS-Link abonnieren, zum Beispiel Alamos FE2 mit einem Monitor im Gerätehaus.
        Der Link enthält die veröffentlichten Übungen mit Titel, Zeit, Ort und Beschreibung, aber keine Zu- oder Absagen und keine Namen.
      </p>
      <p class="hint">
        Eine einzelne Übung nimmst du im Planer unter <strong>Weitere Aktionen → Einstellungen der Übung</strong> heraus. Dienste nur für ausgewählte Personen stehen nie im Kalender.
      </p>
      <p v-if="departments.activeDepartment" class="department">Abteilung: <strong>{{ departments.activeDepartment.name }}</strong></p>
      <div v-else class="field">
        <label for="department-calendar-department">Abteilung</label>
        <Select v-model="chosen" input-id="department-calendar-department" :options="departments.departments" option-label="name" option-value="id" placeholder="Abteilung wählen" />
      </div>
      <CalendarAddresses v-if="department" :key="department" :store="store" :texts="texts" />
    </div>
  </AppDialog>
</template>

<script setup lang="ts">
/** Secret addresses under which other systems read the services of a department. */
import { computed, ref, watch } from 'vue'
import Select from 'primevue/select'
import AppDialog from '@/components/common/AppDialog.vue'
import CalendarAddresses, { type AddressTexts } from '@/components/CalendarAddresses.vue'
import { useDepartmentCalendarStore } from '@/stores/calendarSubscriptions'
import { useDepartmentsStore } from '@/stores/departments'

const visible = defineModel<boolean>('visible', { required: true })
const store = useDepartmentCalendarStore()
const departments = useDepartmentsStore()
const chosen = ref<number | null>(null)
const department = computed(() => departments.activeDepartmentId ?? chosen.value)

const texts = computed<AddressTexts>(() => ({
  noun: 'Kalender-Link',
  nameLabel: 'Name, z. B. „Monitor Fahrzeughalle“',
  createLabel: 'Link anlegen',
  off: 'Kalender-Links sind ausgeschaltet. Die Administration schaltet sie unter Einstellungen → Dienste mit „Kalender-Abo erlauben“ frei.',
  full: `Mehr als ${store.overview?.max} Links je Abteilung sind nicht möglich. Widerrufe zuerst einen, den ihr nicht mehr braucht.`,
  secretTitle: 'Die Adresse – sie wird nur jetzt angezeigt',
  secretHint: 'Wer sie kennt, sieht die Termine der Abteilung, ganz ohne Anmeldung.',
  revoked: 'Der Kalender-Link wurde widerrufen.',
  footer: `Ein Link, der ${store.overview?.unused_days} Tage nicht abgerufen wird, läuft ab. Er bleibt gültig, auch wenn die Person, die ihn angelegt hat, ausscheidet. Lege dann bei Bedarf einen neuen an und widerrufe den alten.`,
}))

watch([visible, department], ([shown, id]) => { if (shown && id) void store.open(id) }, { immediate: true })
</script>

<style scoped>
.department-calendar { display: flex; flex-direction: column; gap: var(--jf-space-2); }
.hint, .department { margin: 0; }
.hint { color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); }
.field { display: flex; flex-direction: column; gap: var(--jf-space-0-5); }
.field label { font-weight: var(--jf-weight-semibold); }
</style>

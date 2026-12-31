<script setup lang="ts">
/** Calendar subscriptions of the own account; the address is a secret and shown once (CAL-01, issue #57). */
import { computed, onMounted } from 'vue'
import CalendarAddresses, { type AddressTexts } from '@/components/CalendarAddresses.vue'
import { useCalendarSubscriptionsStore } from '@/stores/calendarSubscriptions'

/** `embedded`: inside a dialog that already carries the heading. */
withDefaults(defineProps<{ embedded?: boolean }>(), { embedded: false })

const store = useCalendarSubscriptionsStore()
const texts = computed<AddressTexts>(() => ({
  noun: 'Kalender-Abo',
  nameLabel: 'Name, z. B. „Mein Handy“',
  createLabel: 'Abo anlegen',
  off: 'Kalender-Abos sind für diese Organisation ausgeschaltet.',
  full: `Mehr als ${store.overview?.max} Abos sind nicht möglich. Widerrufe zuerst eines, das du nicht mehr brauchst.`,
  secretTitle: 'Deine Adresse – sie wird nur jetzt angezeigt',
  secretHint: 'Wer sie kennt, sieht deine Diensttermine, ganz ohne Anmeldung. Bei einem Online-Kalender wie Google oder Outlook liegt sie auch beim Anbieter.',
  revoked: 'Das Kalender-Abo wurde widerrufen.',
  footer: `Ein Abo, das ${store.overview?.unused_days} Tage nicht abgerufen wird, läuft ab. Eine Passwortänderung beendet Abos nicht; widerrufe sie hier, zum Beispiel wenn ein Gerät verloren geht.`,
}))

onMounted(() => { void store.fetchOverview() })
</script>

<template>
  <section class="calendar-abo" :class="{ 'calendar-abo--embedded': embedded }" :aria-labelledby="embedded ? undefined : 'calendar-abo-heading'">
    <h3 v-if="!embedded" id="calendar-abo-heading"><i class="pi pi-calendar" aria-hidden="true" /> Kalender-Abo</h3>
    <p class="hint">
      Zeigt deine Dienste in deiner Kalender-App, mit (+) für zugesagt, (-) für abgesagt und (?) für offen.
      Wie schnell Änderungen erscheinen, bestimmt die App; das kann einige Stunden dauern.
    </p>
    <CalendarAddresses :store="store" :texts="texts" app-link />
  </section>
</template>

<style scoped>
.calendar-abo { display: flex; flex-direction: column; gap: 1rem; margin-bottom: 2rem; }
.calendar-abo--embedded { margin-bottom: 0; }
h3 { display: flex; align-items: center; gap: .5rem; margin: 0; }
.hint { margin: 0; color: var(--text-color-secondary); font-size: .9rem; }
</style>

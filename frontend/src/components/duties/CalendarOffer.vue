<template>
  <section v-if="calendar.overview?.enabled" class="calendar-offer" aria-labelledby="calendar-offer-title">
    <i class="pi pi-calendar-plus calendar-offer__icon" aria-hidden="true"></i>
    <div class="calendar-offer__text">
      <h2 id="calendar-offer-title">Dienste im eigenen Kalender</h2>
      <p>{{ hint }}</p>
    </div>
    <Button :label="count ? 'Kalender-Abos verwalten' : 'Kalender abonnieren'" severity="secondary" outlined @click="open = true" />
    <!-- Closing removes the content and with it an address that was just shown. -->
    <AppDialog v-model:visible="open" header="Kalender-Abo" :style="{ width: '40rem', maxWidth: 'calc(100vw - 24px)' }">
      <CalendarSubscriptions embedded />
    </AppDialog>
  </section>
</template>

<script setup lang="ts">
/** Offers the calendar subscription next to the own services; hidden while the organisation has it switched off. */
import { computed, onMounted, ref } from 'vue'
import Button from 'primevue/button'
import AppDialog from '@/components/common/AppDialog.vue'
import CalendarSubscriptions from '@/components/CalendarSubscriptions.vue'
import { useCalendarSubscriptionsStore } from '@/stores/calendarSubscriptions'

const calendar = useCalendarSubscriptionsStore()
const open = ref(false)
const count = computed(() => calendar.overview?.subscriptions.length ?? 0)
const hint = computed(() => {
  if (!count.value) return 'Abonniere deine Dienste auf dem Handy oder am PC. Neue Termine und Änderungen erscheinen dort von selbst.'
  return count.value === 1 ? '1 Kalender-Abo ist eingerichtet.' : `${count.value} Kalender-Abos sind eingerichtet.`
})
onMounted(() => { void calendar.fetchOverview() })
</script>

<style scoped>
.calendar-offer { display: flex; flex-wrap: wrap; align-items: center; gap: var(--jf-space-1) var(--jf-space-1-5); padding: var(--jf-space-1-5) var(--jf-space-2); border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-lg); background: var(--jf-color-card); }
.calendar-offer__icon { color: var(--jf-color-primary); font-size: 1.25rem; }
.calendar-offer__text { flex: 1 1 14rem; min-width: 0; }
h2 { margin: 0; font-size: var(--jf-text-md); font-weight: var(--jf-weight-semibold); }
p { margin: 0; color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); }
.calendar-offer :deep(.p-button) { min-height: var(--jf-touch-target); }
</style>

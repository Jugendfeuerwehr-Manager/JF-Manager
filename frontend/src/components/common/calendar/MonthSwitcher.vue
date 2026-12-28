<template>
  <div class="cal-period" role="group" aria-label="Monat wählen">
    <Button icon="pi pi-chevron-left" text severity="secondary" aria-label="Vorheriger Monat" @click="shift(-1)" />
    <h2 class="cal-title" aria-live="polite">{{ monthLabel(year, month) }}</h2>
    <Button icon="pi pi-chevron-right" text severity="secondary" aria-label="Nächster Monat" @click="shift(1)" />
    <Button label="Heute" severity="secondary" outlined class="cal-today-button" @click="goToday" />
  </div>
</template>

<script setup lang="ts">
import Button from 'primevue/button'
import { monthLabel } from '@/utils/calendarLayout'

/** Month navigation shared by all month calendars; `month` is 0-based. */
const year = defineModel<number>('year', { required: true })
const month = defineModel<number>('month', { required: true })

function goTo(date: Date) {
  year.value = date.getFullYear()
  month.value = date.getMonth()
}
const shift = (by: number) => goTo(new Date(year.value, month.value + by, 1))
const goToday = () => goTo(new Date())
</script>

<style scoped>
.cal-period {
  display: flex;
  align-items: center;
  gap: var(--jf-space-0-5);
  min-width: 0;
}

.cal-title {
  margin: 0;
  min-width: 9.5rem;
  font-size: var(--jf-text-lg);
  font-weight: var(--jf-weight-bold);
  line-height: var(--jf-leading-tight);
  color: var(--jf-color-text);
  text-align: center;
  white-space: nowrap;
}

.cal-today-button {
  margin-left: var(--jf-space-1);
}

.cal-period :deep(.p-button) {
  min-height: var(--jf-touch-target);
}

.cal-period :deep(.p-button-icon-only) {
  min-width: var(--jf-touch-target);
}

@container month-calendar (max-width: 40rem) {
  .cal-period { justify-content: space-between; }
  .cal-title { flex: 1; min-width: 0; font-size: var(--jf-text-md); }
  .cal-today-button { margin-left: 0; }
}
</style>

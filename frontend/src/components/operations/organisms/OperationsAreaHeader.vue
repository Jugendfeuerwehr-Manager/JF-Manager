<template>
  <div class="ops-area-head">
    <OverviewHeader eyebrow="Feuerwehr" :title="title" :subtitle="subtitle">
      <template #badge><MpfSyncedBadge /></template>
      <template v-if="$slots.actions" #actions><slot name="actions" /></template>
    </OverviewHeader>
    <SectionTabs :tabs="tabs" label="Bereich Einsatzdienst" />
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import OverviewHeader from '@/components/layout/OverviewHeader.vue'
import SectionTabs, { type SectionTab } from '@/components/layout/SectionTabs.vue'
import MpfSyncedBadge from '@/components/layout/MpfSyncedBadge.vue'
import { operationsApi } from '@/api/operations'
import { moduleEnabled } from '@/composables/useClientConfiguration'
import { useAuthStore } from '@/stores/auth'

/** Einsätze, Einweisungen, Auswertung and Berichtsvorlagen form one area "Einsatzdienst"; each tab disappears with its module or right. */
const props = defineProps<{ active: 'operations' | 'briefings' | 'statistics' | 'templates' | 'seats' }>()
const auth = useAuthStore()
const mayOperations = computed(() => moduleEnabled('operations') && auth.hasPerm('operations.view_operation'))
const mayBriefings = computed(() => moduleEnabled('briefings') && auth.hasPerm('operations.view_briefing'))
const mayTemplates = computed(() => moduleEnabled('operations') && auth.hasPerm('operations.change_reporttemplate'))
const maySeats = computed(() => moduleEnabled('operations') && auth.hasPerm('operations.change_seatplan'))
const dueCount = ref(0)

const tabs = computed<SectionTab[]>(() => [
  ...(mayOperations.value ? [{ key: 'operations', label: 'Einsätze', icon: 'pi pi-bolt', to: { name: 'operations' }, active: props.active === 'operations' }] : []),
  ...(mayBriefings.value
    ? [{ key: 'briefings', label: 'Einweisungen', icon: 'pi pi-check-square', to: { name: 'briefings' }, active: props.active === 'briefings', count: dueCount.value, countLabel: 'Wiederholungen fällig' }]
    : []),
  ...(mayOperations.value ? [{ key: 'statistics', label: 'Auswertung', icon: 'pi pi-chart-bar', to: { name: 'operation-statistics' }, active: props.active === 'statistics' }] : []),
  ...(mayTemplates.value ? [{ key: 'templates', label: 'Berichtsvorlagen', icon: 'pi pi-file-edit', to: { name: 'report-templates' }, active: props.active === 'templates' }] : []),
  ...(maySeats.value ? [{ key: 'seats', label: 'Sitzpläne', icon: 'pi pi-th-large', to: { name: 'seat-plans' }, active: props.active === 'seats' }] : []),
])
const title = computed(() => (tabs.value.length > 1 ? 'Einsatzdienst' : props.active === 'briefings' ? 'Einweisungen' : 'Einsätze'))
const SUBTITLES: Record<typeof props.active, string> = {
  operations: 'Die Fahrzeugführung schreibt den Fahrzeugbericht, die Einsatzleitung prüft und schließt ab.',
  briefings: 'Unterweisungen mit Wiederholungsdatum und Rückmeldung der Teilnehmenden.',
  statistics: 'Einsätze eines Jahres nach Art und Monat, ohne Namen.',
  templates: 'Welche Fragen in Fahrzeug- und Gesamtberichten stehen.',
  seats: 'Welche Plätze die Fahrzeugführung am Tablet besetzt.',
}
const subtitle = computed(() => SUBTITLES[props.active])

onMounted(async () => {
  if (!mayBriefings.value) return
  try {
    dueCount.value = (await operationsApi.dueBriefings()).data.length
  } catch {
    dueCount.value = 0 // Nur ein Hinweis am Reiter
  }
})
</script>

<style scoped>
.ops-area-head { display: grid; gap: var(--jf-space-2); }
.ops-area-head :deep(.overview-header) { margin-bottom: 0; }
</style>

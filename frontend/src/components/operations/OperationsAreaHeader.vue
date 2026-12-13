<template>
  <div class="ops-area-head">
    <OverviewHeader eyebrow="Feuerwehr" :title="title" :subtitle="subtitle">
      <template #badge><MpfSyncedBadge /></template>
      <template v-if="$slots.actions" #actions><slot name="actions" /></template>
    </OverviewHeader>
    <AreaTabs :tabs="tabs" label="Bereich Einsatzdienst" />
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import OverviewHeader from '@/components/layout/OverviewHeader.vue'
import AreaTabs, { type AreaTab } from '@/components/layout/AreaTabs.vue'
import MpfSyncedBadge from '@/components/layout/MpfSyncedBadge.vue'
import { operationsApi } from '@/api/operations'
import { moduleEnabled } from '@/composables/useClientConfiguration'
import { useAuthStore } from '@/stores/auth'

/** Einsätze and Einweisungen form one area "Einsatzdienst"; each tab disappears with its module or right. */
const props = defineProps<{ active: 'operations' | 'briefings' }>()
const auth = useAuthStore()
const mayOperations = computed(() => moduleEnabled('operations') && auth.hasPerm('operations.view_operation'))
const mayBriefings = computed(() => moduleEnabled('briefings') && auth.hasPerm('operations.view_briefing'))
const dueCount = ref(0)

const tabs = computed<AreaTab[]>(() => [
  ...(mayOperations.value ? [{ key: 'operations', label: 'Einsätze', icon: 'pi pi-bolt', to: { name: 'operations' }, active: props.active === 'operations' }] : []),
  ...(mayBriefings.value
    ? [{ key: 'briefings', label: 'Einweisungen', icon: 'pi pi-check-square', to: { name: 'briefings' }, active: props.active === 'briefings', count: dueCount.value, countLabel: 'Wiederholungen fällig' }]
    : []),
])
const title = computed(() => (tabs.value.length > 1 ? 'Einsatzdienst' : props.active === 'operations' ? 'Einsätze' : 'Einweisungen'))
const subtitle = computed(() =>
  props.active === 'operations'
    ? 'Anlegen in Sekunden, Kräfte buchen sich selbst ein, die Einsatzleitung bestätigt und schließt ab.'
    : 'Unterweisungen mit Wiederholungsdatum und Rückmeldung der Teilnehmenden.',
)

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

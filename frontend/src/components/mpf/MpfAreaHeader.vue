<template>
  <div class="mpf-area-head">
    <OverviewHeader eyebrow="Verwaltung" title="MPF-Anbindung" :subtitle="subtitle">
      <template v-if="$slots.actions" #actions><slot name="actions" /></template>
    </OverviewHeader>
    <AreaTabs :tabs="tabs" label="Bereich MPF-Anbindung" />
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import OverviewHeader from '@/components/layout/OverviewHeader.vue'
import AreaTabs, { type AreaTab } from '@/components/layout/AreaTabs.vue'
import { useAuthStore } from '@/stores/auth'

/** Connection and adopted MPF accounts are one area; each tab needs its own right. */
const props = defineProps<{ active: 'connection' | 'accounts' }>()
const auth = useAuthStore()
const tabs = computed<AreaTab[]>(() => [
  ...(auth.hasPerm('external_sync.view_syncjob')
    ? [{ key: 'connection', label: 'Verbindung', icon: 'pi pi-link', to: { name: 'mpf-connection' }, active: props.active === 'connection' }]
    : []),
  ...(auth.hasPerm('departments.can_assign_roles')
    ? [{ key: 'accounts', label: 'Benutzer aus MPF', icon: 'pi pi-users', to: { name: 'mpf-accounts' }, active: props.active === 'accounts' }]
    : []),
])
const subtitle = computed(() =>
  props.active === 'connection'
    ? 'Abgleich mit MPF über den Connector auf dem Server der Wehr – Einrichtung, Zustand und führende Bereiche.'
    : 'Konten und Rechte aus MPF als Vorschlag. Wirksam wird ein Recht erst mit deiner Freigabe; Passwörter werden nie übernommen.',
)
</script>

<style scoped>
.mpf-area-head { display: grid; gap: var(--jf-space-2); }
.mpf-area-head :deep(.overview-header) { margin-bottom: 0; }
</style>

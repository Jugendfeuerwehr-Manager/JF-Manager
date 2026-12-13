<template>
  <div class="area">
    <OverviewHeader eyebrow="Feuerwehr" title="Geräte & PSA" subtitle="Einzelstücke mit Nummer, Zuteilung und Prüfpflicht – getrennt von der Kleiderkammer.">
      <template #badge><MpfSyncedBadge /></template>
      <template #actions>
        <Button
          v-if="canInspect"
          label="Prüfungen erfassen"
          icon="pi pi-check-square"
          severity="secondary"
          outlined
          aria-haspopup="true"
          aria-controls="equipment-inspect-menu"
          @click="inspectMenu?.toggle($event)"
        />
        <Menu id="equipment-inspect-menu" ref="inspectMenu" :model="inspectItems" popup />
        <Button label="Scannen" icon="pi pi-qrcode" severity="secondary" outlined @click="router.push({ name: 'equipment-find' })" />
        <Button v-if="canCreate" label="Neues Stück" icon="pi pi-plus" @click="createOpen = true" />
      </template>
    </OverviewHeader>

    <nav class="tabs" aria-label="Bereich Geräte & PSA">
      <RouterLink
        v-for="tab in visibleTabs"
        :key="tab.name"
        :to="{ name: tab.name }"
        class="tab"
        :class="{ 'is-active': isActive(tab) }"
        :aria-current="isActive(tab) ? 'page' : undefined"
      >
        <i :class="tab.icon" aria-hidden="true"></i>{{ tab.label }}
      </RouterLink>
    </nav>

    <RouterView v-slot="{ Component }">
      <component :is="Component" :key="createdKey" />
    </RouterView>

    <AssetEditDialog v-if="createOpen" v-model:visible="createOpen" mode="new" @saved="onCreated" />
  </div>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import { RouterLink, RouterView, useRoute, useRouter } from 'vue-router'
import Button from 'primevue/button'
import Menu from 'primevue/menu'
import OverviewHeader from '@/components/layout/OverviewHeader.vue'
import MpfSyncedBadge from '@/components/layout/MpfSyncedBadge.vue'
import AssetEditDialog from '@/components/equipment/AssetEditDialog.vue'
import { useAuthStore } from '@/stores/auth'
import type { AssetDetail } from '@/types/equipment'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()
const canInspect = computed(() => auth.hasPerm('equipment.add_assetinspection'))
const canCreate = computed(() => auth.hasPerm('equipment.add_asset'))
const createOpen = ref(false)
const createdKey = ref(0)
const inspectMenu = ref<InstanceType<typeof Menu> | null>(null)

interface Tab { name: string; label: string; icon: string; perm?: string | string[]; also?: string[] }
const tabs: Tab[] = [
  { name: 'equipment-overview', label: 'Übersicht', icon: 'pi pi-home' },
  { name: 'equipment-stock', label: 'Bestand', icon: 'pi pi-list' },
  { name: 'equipment-sets', label: 'Sets', icon: 'pi pi-link' },
  { name: 'equipment-due', label: 'Prüffristen', icon: 'pi pi-calendar', perm: 'equipment.view_assetinspection' },
  { name: 'equipment-vehicles', label: 'Fahrzeuge', icon: 'pi pi-truck' },
  {
    name: 'equipment-masterdata',
    label: 'Stammdaten',
    icon: 'pi pi-sliders-h',
    perm: ['equipment.change_inspectiontype', 'catalogs.change_valuelistentry'],
    also: ['equipment-groups', 'equipment-inspection-types', 'equipment-value-lists', 'equipment-rooms', 'equipment-articles'],
  },
]
const visibleTabs = computed(() =>
  tabs.filter((tab) => !tab.perm || (Array.isArray(tab.perm) ? tab.perm.some((p) => auth.hasPerm(p)) : auth.hasPerm(tab.perm)))
)
function isActive(tab: Tab) {
  const name = String(route.name ?? '')
  return name === tab.name || (tab.also ?? []).includes(name)
}

const inspectItems = [
  { label: 'Stück für Stück scannen', icon: 'pi pi-qrcode', command: () => router.push({ name: 'equipment-find', query: { serie: '1' } }) },
  { label: 'Aus der Fälligkeitsliste', icon: 'pi pi-calendar', command: () => router.push({ name: 'equipment-due' }) },
  { label: 'Prüfbericht (PDF) übernehmen', icon: 'pi pi-file-pdf', command: () => router.push({ name: 'equipment-report-import' }) },
]

function onCreated(asset: AssetDetail) {
  createdKey.value += 1
  void router.push({ name: 'equipment-stock', query: { asset: String(asset.id) } })
}
</script>

<style scoped>
.area { display: grid; grid-template-columns: minmax(0, 1fr); gap: var(--jf-space-2); }
.area :deep(.overview-header) { margin-bottom: 0; }
.tabs { display: flex; gap: var(--jf-space-0-5); overflow-x: auto; border-bottom: 1px solid var(--jf-color-border); scrollbar-width: thin; }
.tab { display: inline-flex; align-items: center; gap: var(--jf-space-1); min-height: var(--jf-touch-target); padding: 0 var(--jf-space-1-5); border-bottom: 2px solid transparent; color: var(--jf-color-text-muted); text-decoration: none; font-size: var(--jf-text-sm); font-weight: var(--jf-weight-medium); white-space: nowrap; }
.tab:hover { color: var(--jf-color-text); background: var(--surface-hover); }
.tab:focus-visible { outline: var(--jf-focus-ring); outline-offset: -2px; }
.tab.is-active { border-bottom-color: var(--jf-color-primary); color: var(--jf-color-selected-text, var(--jf-color-primary)); font-weight: var(--jf-weight-semibold); }
.tab i { font-size: 0.875rem; }
</style>

<template>
  <section v-if="gaps.length || store.swapBacks.length" class="card" aria-labelledby="load-state-title">
    <div><h2 id="load-state-title">Was auf den Fahrzeugen fehlt</h2><p class="muted">Vermisste Stücke und solche, die defekt oder in der Werkstatt sind</p></div>
    <ul v-if="gaps.length" class="tiles">
      <li v-for="vehicle in gaps" :key="vehicle.id" class="tile">
        <RouterLink :to="{ name: 'equipment-vehicles', query: { id: String(vehicle.id) } }"><strong>{{ vehicle.name }}</strong></RouterLink>
        <StatusBadge :label="vehicle.missing.length ? 'unvollständig' : 'Stücke in der Werkstatt'" :severity="vehicle.missing.length ? 'danger' : 'warning'" />
        <span v-if="vehicle.missing.length">Fehlt: {{ names(vehicle.missing) }}</span>
        <span v-if="vehicle.in_workshop.length">Gesperrt oder in der Werkstatt: {{ names(vehicle.in_workshop) }}</span>
      </li>
    </ul>
    <template v-if="store.swapBacks.length">
      <h3>Zurücktauschen</h3>
      <ul class="rows">
        <li v-for="order in store.swapBacks" :key="order.id">
          <span><strong>{{ assetLabel(order.asset) }}</strong> ist wieder einsatzbereit. Auf {{ order.origin_vehicle?.name }} liegt noch {{ order.replacement ? assetLabel(order.replacement) : 'der Ersatz' }}.</span>
          <Button v-if="mayChange" label="Zurückgetauscht" icon="pi pi-sync" severity="secondary" outlined :loading="store.busy" @click="store.swapBack(order.id)" />
        </li>
      </ul>
      <p v-if="store.error" class="error" role="alert">{{ store.error }}</p>
    </template>
  </section>
</template>

<script setup lang="ts">
import { computed, onMounted } from 'vue'
import { RouterLink } from 'vue-router'
import Button from 'primevue/button'
import StatusBadge from '@/components/common/StatusBadge.vue'
import { useAuthStore } from '@/stores/auth'
import { useWorkPackagesStore } from '@/stores/workPackages'
import type { AssetRef } from '@/types/equipment'
import { assetLabel } from '@/utils/workPackages'

const store = useWorkPackagesStore()
const auth = useAuthStore()
const mayChange = computed(() => auth.hasPerm('equipment.change_asset'))
const gaps = computed(() => store.vehicles.filter((vehicle) => vehicle.missing.length || vehicle.in_workshop.length))
const names = (assets: AssetRef[]) => [...assets.slice(0, 4).map(assetLabel), ...(assets.length > 4 ? [`${assets.length - 4} weitere`] : [])].join(', ')
onMounted(() => void store.fetchLoadState().catch(() => undefined)) // only an extra on this page
</script>

<style scoped>
.card { display: grid; gap: var(--jf-space-1-5); padding: 1.25rem; border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-lg); background: var(--jf-color-card); }
h2 { margin: 0; font-size: var(--jf-text-lg); }
h3 { margin: 0; font-size: var(--jf-text-md); }
.muted { margin: 0; color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); }
.tiles, .rows { list-style: none; margin: 0; padding: 0; }
.tiles { display: grid; grid-template-columns: repeat(auto-fill, minmax(min(18rem, 100%), 1fr)); gap: var(--jf-space-1-5); }
.tile { display: grid; gap: var(--jf-space-0-5); justify-items: start; align-content: start; padding: var(--jf-space-1-5) var(--jf-space-2); border-radius: var(--jf-radius-md); background: var(--jf-color-ground); font-size: var(--jf-text-sm); }
.tile a { color: var(--jf-color-text); }
.rows li { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: var(--jf-space-1); padding: var(--jf-space-1) 0; border-top: 1px solid var(--jf-color-border); font-size: var(--jf-text-sm); }
.error { margin: 0; color: var(--jf-color-danger); font-size: var(--jf-text-sm); }
</style>

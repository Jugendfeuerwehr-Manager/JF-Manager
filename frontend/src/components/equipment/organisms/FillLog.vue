<template>
  <section class="fills" aria-labelledby="fills-title">
    <div class="fills__head">
      <h3 id="fills-title">Füllprotokoll</h3>
      <Button v-if="asset.may?.inspect && asset.status !== 'defect'" label="Füllung eintragen" icon="pi pi-plus" size="small" severity="secondary" outlined @click="open = true" />
    </div>
    <ul v-if="fills.length" class="rows">
      <li v-for="fill in fills" :key="fill.id">
        <strong>{{ fill.pressure }} bar</strong>
        <span class="muted">{{ [formatTime(fill.filled_at), fill.filled_by, fill.visual_ok ? '' : 'Sichtprüfung nicht in Ordnung', fill.notes].filter(Boolean).join(' · ') }}</span>
      </li>
    </ul>
    <p v-else class="muted">Noch keine Füllung eingetragen.</p>
    <FillDialog v-if="open" v-model:visible="open" :assets="[asset]" @done="load" />
  </section>
</template>

<script setup lang="ts">
import { ref, watch } from 'vue'
import Button from 'primevue/button'
import FillDialog from '@/components/equipment/molecules/FillDialog.vue'
import { useWorkPackagesStore } from '@/stores/workPackages'
import type { AssetDetail, CylinderFill } from '@/types/equipment'

const props = defineProps<{ asset: AssetDetail }>()
const store = useWorkPackagesStore()
const fills = ref<CylinderFill[]>([])
const open = ref(false)
const formatTime = (value: string) => new Date(value).toLocaleString('de-DE', { dateStyle: 'medium', timeStyle: 'short' })
async function load() {
  fills.value = (await store.fills(props.asset.id)) ?? []
}
watch(() => props.asset.id, load, { immediate: true })
</script>

<style scoped>
.fills { display: grid; gap: var(--jf-space-1); }
.fills__head { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: var(--jf-space-1); }
h3 { margin: 0; font-size: var(--jf-text-md); }
.rows { list-style: none; margin: 0; padding: 0; }
.rows li { display: grid; gap: 2px; padding: var(--jf-space-1) 0; border-top: 1px solid var(--jf-color-border); font-size: var(--jf-text-sm); }
.muted { margin: 0; color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); }
</style>

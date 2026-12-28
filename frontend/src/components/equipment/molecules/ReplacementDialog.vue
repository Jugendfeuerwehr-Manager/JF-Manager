<template>
  <AppDialog kind="short" :visible="visible" header="Ersatz verladen" :style="{ width: 'min(28rem, 96vw)' }" @update:visible="emit('update:visible', $event)">
    <p class="muted">Der Ersatz kommt auf {{ order.asset.vehicle?.name }}{{ order.asset.compartment ? `, ${order.asset.compartment}` : '' }}. Sobald {{ assetLabel(order.asset) }} wieder einsatzbereit ist, erinnert die Werkstatt an den Rücktausch.</p>
    <p v-if="loading" class="muted" role="status">Freie Stücke werden gesucht …</p>
    <ul v-else-if="options.length" class="options">
      <li v-for="asset in options" :key="asset.id">
        <button type="button" class="option" :disabled="store.busy" @click="choose(asset.id)">
          <strong>{{ assetLabel(asset) }}</strong><span class="muted">{{ asset.place_label || 'ohne Lagerort' }}</span>
        </button>
      </li>
    </ul>
    <p v-else class="muted">Kein freies, einsatzbereites Stück der gleichen Art gefunden.</p>
    <p v-if="store.error" class="error" role="alert">{{ store.error }}</p>
  </AppDialog>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'
import AppDialog from '@/components/common/AppDialog.vue'
import { useWorkPackagesStore } from '@/stores/workPackages'
import type { AssetRef, WorkOrder } from '@/types/equipment'
import { assetLabel } from '@/utils/workPackages'

const props = defineProps<{ visible: boolean; order: WorkOrder }>()
const emit = defineEmits<{ 'update:visible': [visible: boolean]; done: [] }>()
const store = useWorkPackagesStore()
const options = ref<(AssetRef & { place_label: string })[]>([])
const loading = ref(true)

onMounted(async () => {
  options.value = (await store.candidates(props.order.id)) ?? []
  loading.value = false
})
async function choose(asset: number) {
  if (!(await store.setReplacement(props.order.id, asset))) return
  emit('done')
  emit('update:visible', false)
}
</script>

<style scoped>
.muted { margin: 0; color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); }
.options { list-style: none; margin: var(--jf-space-1-5) 0 0; padding: 0; display: grid; gap: var(--jf-space-1); }
.option { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 0 var(--jf-space-1); width: 100%; min-height: 3rem; padding: var(--jf-space-0-5) var(--jf-space-1-5); border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-md); background: var(--jf-color-card); color: var(--jf-color-text); font: inherit; text-align: left; cursor: pointer; }
.option:focus-visible { outline: var(--jf-focus-ring); outline-offset: 2px; }
.error { color: var(--jf-color-danger); font-size: var(--jf-text-sm); }
</style>

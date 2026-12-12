<template>
  <div class="md">
    <MasterdataNav />

    <section class="card" aria-labelledby="groups-title">
      <div>
        <h2 id="groups-title">Gerätegruppen</h2>
        <p class="muted">Anzeigename und Reihenfolge im JF Manager. Das Kürzel entspricht dem MPF-Modul und bleibt fest; der Abgleich überschreibt die Namen nicht.</p>
      </div>

      <StateView v-if="state" :kind="state" @retry="load" />
      <ol v-else class="groups">
        <li v-for="(g, index) in groups" :key="g.id" class="group">
          <span class="group__code mono">{{ g.code }}</span>
          <label class="group__name">
            <span class="sr-only">Name der Gruppe {{ g.code }}</span>
            <InputText v-model="g.name" maxlength="100" :disabled="!canChange" @change="rename(g)" @keydown.enter.prevent="rename(g)" />
          </label>
          <span class="muted small group__meta">{{ g.kind_display }} · {{ g.asset_count ?? 0 }} Stücke</span>
          <span v-if="canChange" class="group__move">
            <Button icon="pi pi-arrow-up" text rounded size="small" severity="secondary" :disabled="index === 0 || busy" :aria-label="`${g.name} nach oben`" @click="move(index, -1)" />
            <Button icon="pi pi-arrow-down" text rounded size="small" severity="secondary" :disabled="index === groups.length - 1 || busy" :aria-label="`${g.name} nach unten`" @click="move(index, 1)" />
          </span>
        </li>
      </ol>
      <p v-if="!canChange" class="muted small">Ändern braucht das Recht „Gerätegruppe ändern“.</p>
    </section>
  </div>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'
import Button from 'primevue/button'
import InputText from 'primevue/inputtext'
import { useToast } from 'primevue/usetoast'
import StateView, { stateForError, type StateKind } from '@/components/common/StateView.vue'
import MasterdataNav from '@/components/equipment/MasterdataNav.vue'
import { equipmentApi } from '@/api/equipment'
import { useAuthStore } from '@/stores/auth'
import type { EquipmentGroup } from '@/types/equipment'
import { classifyApiError, getApiErrorMessage } from '@/utils/apiError'

const toast = useToast()
const canChange = useAuthStore().hasPerm('equipment.change_equipmentgroup')
const groups = ref<EquipmentGroup[]>([])
const saved = new Map<number, string>()
const state = ref<StateKind | null>('loading')
const busy = ref(false)

async function load() {
  try {
    groups.value = (await equipmentApi.groups()).data
    for (const g of groups.value) saved.set(g.id, g.name)
    state.value = null
  } catch (error) {
    state.value = stateForError(classifyApiError(error))
  }
}

async function rename(group: EquipmentGroup) {
  const name = group.name.trim()
  if (!name || name === saved.get(group.id)) {
    group.name = saved.get(group.id) ?? group.name
    return
  }
  try {
    await equipmentApi.updateGroup(group.id, { name })
    saved.set(group.id, name)
    toast.add({ severity: 'success', summary: `${group.code}: „${name}“`, life: 2000 })
  } catch (error) {
    group.name = saved.get(group.id) ?? group.name
    toast.add({ severity: 'error', summary: 'Nicht gespeichert', detail: getApiErrorMessage(error, 'Bitte erneut versuchen.'), life: 4000 })
  }
}

async function move(index: number, by: -1 | 1) {
  const list = [...groups.value]
  const [item] = list.splice(index, 1)
  list.splice(index + by, 0, item!)
  groups.value = list
  busy.value = true
  try {
    await equipmentApi.reorderGroups(list.map((g) => g.id))
  } catch (error) {
    toast.add({ severity: 'error', summary: 'Reihenfolge nicht gespeichert', detail: getApiErrorMessage(error, 'Bitte erneut versuchen.'), life: 4000 })
    await load()
  } finally {
    busy.value = false
  }
}

onMounted(load)
</script>

<style scoped>
.md { display: grid; grid-template-columns: minmax(0, 1fr); gap: var(--jf-space-2); align-items: start; }
@media (min-width: 1000px) { .md { grid-template-columns: 13rem minmax(0, 46rem); } }
.card { display: grid; gap: var(--jf-space-1-5); padding: var(--jf-space-2); border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-lg); background: var(--jf-color-card); min-width: 0; }
.card h2 { margin: 0; font-size: var(--jf-text-lg); }
.muted { margin: 0; color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); }
.small { font-size: var(--jf-text-xs); }
.groups { list-style: none; margin: 0; padding: 0; }
.group { display: flex; flex-wrap: wrap; align-items: center; gap: var(--jf-space-1); min-height: 3.25rem; border-top: 1px solid var(--jf-color-border); }
.group__code { width: 3.5rem; flex: none; }
.group__name { flex: 1 1 12rem; min-width: 0; }
.group__name :deep(input) { width: 100%; }
.group__meta { flex: 0 0 auto; }
.group__move { display: inline-flex; }
.mono { font-family: ui-monospace, Consolas, monospace; font-weight: var(--jf-weight-semibold); }
.sr-only { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); white-space: nowrap; }
</style>

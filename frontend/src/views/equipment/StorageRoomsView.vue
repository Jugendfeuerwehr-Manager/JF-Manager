<template>
  <div class="md">
    <MasterdataNav />

    <section class="card" aria-labelledby="rooms-title">
      <div class="head">
        <div>
          <h2 id="rooms-title">Lagerplätze</h2>
          <p class="muted">Lagerplätze sind die Lagerorte der Inventarverwaltung – angelegt, umbenannt und sortiert wird nur dort. Ein eingelagertes Stück steht in MPF mit diesem Namen als „Standort“; Umbenennen im Inventar zieht alle Stücke mit.</p>
        </div>
        <RouterLink :to="{ name: 'inventory-locations' }" class="p-button p-button-outlined p-button-sm head__link">
          <i class="pi pi-external-link" aria-hidden="true"></i> Lagerorte pflegen
        </RouterLink>
      </div>

      <StateView v-if="state" :kind="state" @retry="load" />
      <template v-else-if="data">
        <p v-if="!data.rooms.length" class="muted">In der Inventarverwaltung gibt es noch keine Lagerorte.</p>
        <ul v-else class="rooms">
          <li v-for="room in data.rooms" :key="room.id" class="room">
            <i class="pi pi-warehouse room__icon" aria-hidden="true"></i>
            <div class="room__text">
              <span class="room__name">{{ room.name }}</span>
              <span v-if="pathOf(room) !== room.name" class="muted">{{ pathOf(room) }}</span>
            </div>
            <RouterLink :to="{ name: 'equipment-stock', query: { room: room.name } }" class="room__count">
              {{ room.count ? `${room.count} ${room.count === 1 ? 'Stück' : 'Stücke'}` : 'leer' }}
            </RouterLink>
          </li>
        </ul>

        <div v-if="data.unlisted.length" class="unlisted">
          <h3>Standorte ohne Lagerort</h3>
          <p class="muted">Diese Standorte stehen nur als Text an Stücken (z. B. aus MPF). Als Lagerort in der Inventarverwaltung angelegt, lassen sie sich auswählen und an einer Stelle pflegen.</p>
          <ul class="rooms">
            <li v-for="item in data.unlisted" :key="item.name" class="room">
              <i class="pi pi-map-marker room__icon" aria-hidden="true"></i>
              <span class="room__text room__name">{{ item.name }}</span>
              <RouterLink :to="{ name: 'equipment-stock', query: { room: item.name } }" class="room__count">{{ item.count }} {{ item.count === 1 ? 'Stück' : 'Stücke' }}</RouterLink>
            </li>
          </ul>
          <Button v-if="data.may_manage" label="Als Lagerorte anlegen" icon="pi pi-check" outlined size="small" :loading="busy" @click="adopt" />
        </div>
      </template>
    </section>
  </div>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'
import Button from 'primevue/button'
import { useToast } from 'primevue/usetoast'
import StateView, { stateForError, type StateKind } from '@/components/common/StateView.vue'
import MasterdataNav from '@/components/equipment/MasterdataNav.vue'
import { equipmentApi } from '@/api/equipment'
import type { StorageRoom, StorageRoomList } from '@/types/equipment'
import { classifyApiError, getApiErrorMessage } from '@/utils/apiError'

const toast = useToast()
const data = ref<StorageRoomList | null>(null)
const state = ref<StateKind | null>('loading')
const busy = ref(false)
/** Voller Pfad, wenn die Bezeichnung (max. 30 Zeichen für MPF) gekürzt ist. */
const pathOf = (room: StorageRoom) => room.path.split(' > ').join(' / ')

async function load() {
  try {
    data.value = (await equipmentApi.rooms()).data
    state.value = null
  } catch (error) {
    state.value = stateForError(classifyApiError(error))
  }
}

async function adopt() {
  if (!data.value) return
  busy.value = true
  try {
    const { data: res } = await equipmentApi.adoptRooms(data.value.unlisted.map((u) => u.name))
    toast.add({ severity: 'success', summary: `${res.created} Lagerorte angelegt`, life: 2500 })
    await load()
  } catch (error) {
    toast.add({ severity: 'error', summary: 'Nicht angelegt', detail: getApiErrorMessage(error, 'Bitte erneut versuchen.'), life: 5000 })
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
.head { display: flex; flex-wrap: wrap; align-items: flex-start; justify-content: space-between; gap: var(--jf-space-1); }
.head > div { flex: 1 1 18rem; }
.head__link { display: inline-flex; align-items: center; gap: 6px; text-decoration: none; }
h3 { margin: 0; font-size: var(--jf-text-base); }
.muted { margin: 0; color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); }
.rooms { list-style: none; margin: 0; padding: 0; }
.room { display: flex; flex-wrap: wrap; align-items: center; gap: var(--jf-space-1); min-height: 3rem; border-top: 1px solid var(--jf-color-border); }
.room__icon { color: var(--jf-color-text-muted); }
.room__text { flex: 1; min-width: 8rem; display: grid; }
.room__name { font-size: var(--jf-text-sm); font-weight: var(--jf-weight-semibold); }
.room__count { font-size: var(--jf-text-sm); color: var(--jf-color-primary); }
.unlisted { display: grid; gap: var(--jf-space-1); padding-top: var(--jf-space-1); }
</style>

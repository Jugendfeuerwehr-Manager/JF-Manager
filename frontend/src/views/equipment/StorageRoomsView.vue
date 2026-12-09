<template>
  <div class="md">
    <MasterdataNav />

    <section class="card" aria-labelledby="rooms-title">
      <div class="head">
        <div>
          <h2 id="rooms-title">Lagerplätze</h2>
          <p class="muted">Wo Stücke liegen, die weder an eine Person ausgegeben noch auf einem Fahrzeug verladen sind. Der Lagerplatz steht in MPF als „Standort“. Lagerorte aus der Inventarverwaltung lassen sich übernehmen und bleiben verknüpft – gepflegt wird nur an einer Stelle.</p>
        </div>
      </div>

      <form v-if="data?.may_manage" class="add" @submit.prevent="add">
        <InputText v-model="newName" placeholder="Neuer Lagerplatz, z. B. Atemschutzwerkstatt" maxlength="30" aria-label="Neuer Lagerplatz" class="add__input" />
        <Button type="submit" label="Anlegen" icon="pi pi-plus" :disabled="!newName.trim()" :loading="busy" />
      </form>

      <StateView v-if="state" :kind="state" @retry="load" />
      <template v-else-if="data">
        <p v-if="!data.rooms.length" class="muted">Noch keine Lagerplätze angelegt.</p>
        <ul v-else class="rooms">
          <li v-for="room in data.rooms" :key="room.id" class="room">
            <template v-if="editing === room.id">
              <form class="edit" @submit.prevent="save(room)">
                <InputText v-model="editName" maxlength="30" aria-label="Name" class="edit__name" :disabled="room.from_inventory" :title="room.from_inventory ? 'Umbenennen in der Inventarverwaltung' : undefined" />
                <InputText v-model="editDescription" maxlength="200" placeholder="Beschreibung (optional)" aria-label="Beschreibung" class="edit__desc" />
                <Button type="submit" label="Speichern" size="small" :loading="busy" />
                <Button type="button" label="Abbrechen" size="small" text severity="secondary" @click="editing = null" />
                <p v-if="room.count && editName.trim() !== room.name" class="muted edit__hint">
                  Der Standort von {{ room.count }} {{ room.count === 1 ? 'Stück' : 'Stücken' }} wird mit umbenannt.
                </p>
              </form>
            </template>
            <template v-else>
              <i class="pi pi-warehouse room__icon" aria-hidden="true"></i>
              <div class="room__text">
                <span class="room__name">{{ room.name }}</span>
                <span v-if="room.description || room.from_inventory" class="muted">{{ [room.from_inventory ? 'aus der Inventarverwaltung' : '', room.description].filter(Boolean).join(' · ') }}</span>
              </div>
              <RouterLink :to="{ name: 'equipment-stock', query: { room: room.name } }" class="room__count">
                {{ room.count ? `${room.count} ${room.count === 1 ? 'Stück' : 'Stücke'}` : 'leer' }}
              </RouterLink>
              <span v-if="data.may_manage" class="room__tools">
                <Button icon="pi pi-pencil" text rounded size="small" severity="secondary" :aria-label="`${room.name} bearbeiten`" @click="startEdit(room)" />
                <Button icon="pi pi-trash" text rounded size="small" severity="secondary" :aria-label="`${room.name} löschen`" @click="remove(room)" />
              </span>
            </template>
          </li>
        </ul>

        <div v-if="data.unlisted.length" class="unlisted">
          <h3>Standorte ohne Lagerplatz</h3>
          <p class="muted">Diese Standorte stehen nur als Text an Stücken (z. B. aus MPF). Als Lagerplatz übernommen, lassen sie sich pflegen und auswählen.</p>
          <ul class="rooms">
            <li v-for="item in data.unlisted" :key="item.name" class="room">
              <i class="pi pi-map-marker room__icon" aria-hidden="true"></i>
              <span class="room__text room__name">{{ item.name }}</span>
              <RouterLink :to="{ name: 'equipment-stock', query: { room: item.name } }" class="room__count">{{ item.count }} {{ item.count === 1 ? 'Stück' : 'Stücke' }}</RouterLink>
            </li>
          </ul>
          <Button v-if="data.may_manage" label="Alle als Lagerplätze übernehmen" icon="pi pi-check" outlined size="small" :loading="busy" @click="adopt" />
        </div>
        <div v-if="data.inventory?.length && data.may_manage" class="unlisted">
          <h3>Aus der Inventarverwaltung</h3>
          <p class="muted">Lagerorte der Kleiderkammer, die noch kein Lagerplatz sind. Übernommen bleiben sie verknüpft: Umbenennen in der Inventarverwaltung ändert den Lagerplatz und den Standort aller Stücke mit.</p>
          <ul class="rooms">
            <li v-for="loc in data.inventory" :key="loc.id" class="room">
              <Checkbox v-model="pickedLocations" :value="loc.id" :input-id="`inv-${loc.id}`" />
              <label :for="`inv-${loc.id}`" class="room__text room__name">{{ loc.name }}</label>
            </li>
          </ul>
          <Button :label="pickedLocations.length ? `${pickedLocations.length} übernehmen` : 'Alle übernehmen'" icon="pi pi-check" outlined size="small" :loading="busy" @click="adoptInventory" />
        </div>
      </template>
    </section>
  </div>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'
import Button from 'primevue/button'
import Checkbox from 'primevue/checkbox'
import InputText from 'primevue/inputtext'
import { useConfirm } from 'primevue/useconfirm'
import { useToast } from 'primevue/usetoast'
import StateView, { stateForError, type StateKind } from '@/components/common/StateView.vue'
import MasterdataNav from '@/components/equipment/MasterdataNav.vue'
import { equipmentApi } from '@/api/equipment'
import type { StorageRoom, StorageRoomList } from '@/types/equipment'
import { classifyApiError, getApiErrorMessage } from '@/utils/apiError'

const toast = useToast()
const confirm = useConfirm()
const data = ref<StorageRoomList | null>(null)
const state = ref<StateKind | null>('loading')
const busy = ref(false)
const newName = ref('')
const editing = ref<number | null>(null)
const editName = ref('')
const editDescription = ref('')
const pickedLocations = ref<number[]>([])

async function load() {
  try {
    data.value = (await equipmentApi.rooms()).data
    state.value = null
  } catch (error) {
    state.value = stateForError(classifyApiError(error))
  }
}

async function run(action: () => Promise<unknown>, done: string) {
  busy.value = true
  try {
    await action()
    toast.add({ severity: 'success', summary: done, life: 2500 })
    await load()
    return true
  } catch (error) {
    toast.add({ severity: 'error', summary: 'Nicht gespeichert', detail: getApiErrorMessage(error, 'Bitte erneut versuchen.'), life: 5000 })
    return false
  } finally {
    busy.value = false
  }
}

async function add() {
  if (await run(() => equipmentApi.saveRoom({ name: newName.value.trim() }), 'Lagerplatz angelegt')) newName.value = ''
}
function startEdit(room: StorageRoom) {
  editing.value = room.id
  editName.value = room.name
  editDescription.value = room.description
}
async function save(room: StorageRoom) {
  const ok = await run(() => equipmentApi.saveRoom({ id: room.id, name: editName.value.trim(), description: editDescription.value.trim() }), 'Lagerplatz gespeichert')
  if (ok) editing.value = null
}
function remove(room: StorageRoom) {
  confirm.require({
    header: `„${room.name}“ löschen?`,
    message: room.count
      ? `Auf dem Lagerplatz liegen ${room.count} ${room.count === 1 ? 'Stück' : 'Stücke'}. Sie stehen danach ohne Ort im Bestand.`
      : 'Der Lagerplatz ist leer.',
    acceptLabel: 'Löschen',
    rejectLabel: 'Abbrechen',
    acceptClass: 'p-button-danger',
    accept: () => void run(() => equipmentApi.deleteRoom(room.id, Boolean(room.count)), 'Lagerplatz gelöscht'),
  })
}
async function adopt() {
  if (!data.value) return
  await run(() => equipmentApi.adoptRooms(data.value!.unlisted.map((u) => u.name)), 'Als Lagerplätze übernommen')
}
async function adoptInventory() {
  if (!data.value) return
  const ids = pickedLocations.value.length ? pickedLocations.value : data.value.inventory.map((l) => l.id)
  if (await run(() => equipmentApi.adoptRooms([], ids), 'Aus der Inventarverwaltung übernommen')) pickedLocations.value = []
}

onMounted(load)
</script>

<style scoped>
.md { display: grid; grid-template-columns: minmax(0, 1fr); gap: var(--jf-space-2); align-items: start; }
@media (min-width: 1000px) { .md { grid-template-columns: 13rem minmax(0, 46rem); } }
.card { display: grid; gap: var(--jf-space-1-5); padding: var(--jf-space-2); border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-lg); background: var(--jf-color-card); min-width: 0; }
.card h2 { margin: 0; font-size: var(--jf-text-lg); }
h3 { margin: 0; font-size: var(--jf-text-base); }
.muted { margin: 0; color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); }
.add { display: flex; gap: var(--jf-space-1); }
.add__input { flex: 1; min-width: 0; }
.rooms { list-style: none; margin: 0; padding: 0; }
.room { display: flex; flex-wrap: wrap; align-items: center; gap: var(--jf-space-1); min-height: 3rem; border-top: 1px solid var(--jf-color-border); }
.room__icon { color: var(--jf-color-text-muted); }
.room__text { flex: 1; min-width: 8rem; display: grid; }
.room__name { font-size: var(--jf-text-sm); font-weight: var(--jf-weight-semibold); }
.room__count { font-size: var(--jf-text-sm); color: var(--jf-color-primary); }
.room__tools { display: inline-flex; }
.edit { flex: 1; display: flex; flex-wrap: wrap; align-items: center; gap: var(--jf-space-1); padding: var(--jf-space-1) 0; }
.edit__name { flex: 1 1 12rem; }
.edit__desc { flex: 2 1 14rem; }
.edit__hint { flex-basis: 100%; }
.unlisted { display: grid; gap: var(--jf-space-1); padding-top: var(--jf-space-1); }
</style>

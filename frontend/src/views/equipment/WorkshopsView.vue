<template>
  <div class="shops">
    <OverviewHeader eyebrow="Feuerwehr" title="Werkstätten" subtitle="Jede Werkstatt arbeitet ihren eigenen Ablauf ab, auf demselben Bestand">
      <template #actions>
        <Button label="Prüfkalender" icon="pi pi-calendar" severity="secondary" outlined @click="router.push({ name: 'workshop-calendar' })" />
        <Button label="Rücklauf erfassen" icon="pi pi-qrcode" severity="secondary" outlined @click="router.push({ name: 'workshop-return' })" />
        <Button v-if="mayManage" label="Neue Werkstatt" icon="pi pi-plus" @click="editing = null; settingsOpen = true" />
      </template>
    </OverviewHeader>

    <StateView v-if="state" :kind="state" @retry="load" />
    <p v-else-if="!workshops.length" class="muted">Noch keine Werkstatt eingerichtet.</p>
    <div v-else class="grid">
      <article v-for="w in workshops" :key="w.id" class="shop">
        <RouterLink :to="{ name: 'workshop-board', params: { id: w.id } }" class="shop__link">
          <span class="shop__head">
            <i :class="w.icon || 'pi pi-wrench'" class="shop__icon" aria-hidden="true"></i>
            <span class="shop__titles">
              <span class="shop__name">{{ w.name }}</span>
              <span class="muted">{{ w.description || `${w.assets ?? 0} Stücke` }}</span>
            </span>
          </span>
          <span class="flow">
            <span v-for="s in w.stations" :key="s.id" class="flow__step" :class="{ 'flow__step--done': s.is_done }">
              <span class="flow__count" :class="{ 'flow__count--over': s.overdue }">{{ s.is_done ? '✓' : s.open }}</span>
              <span class="flow__name">{{ s.name }}</span>
            </span>
          </span>
        </RouterLink>
        <span class="shop__foot">
          <span class="muted">{{ w.assets ?? 0 }} Stücke · {{ openTotal(w) }} offen<template v-if="overdueTotal(w)"> · <strong class="over">{{ overdueTotal(w) }} überfällig</strong></template></span>
          <Button v-if="mayManage" label="Einrichten" icon="pi pi-cog" text size="small" @click="editing = w; settingsOpen = true" />
        </span>
      </article>
    </div>

    <LoadStateCard />

    <WorkshopSettingsDialog v-if="settingsOpen" v-model:visible="settingsOpen" :workshop="editing" @saved="load" @delete="remove" />
  </div>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { RouterLink, useRouter } from 'vue-router'
import Button from 'primevue/button'
import { useConfirm } from 'primevue/useconfirm'
import { useToast } from 'primevue/usetoast'
import OverviewHeader from '@/components/layout/OverviewHeader.vue'
import StateView, { stateForError, type StateKind } from '@/components/common/StateView.vue'
import WorkshopSettingsDialog from '@/components/equipment/WorkshopSettingsDialog.vue'
import LoadStateCard from '@/components/equipment/organisms/LoadStateCard.vue'
import { equipmentApi } from '@/api/equipment'
import type { Workshop } from '@/types/equipment'
import { classifyApiError, getApiErrorMessage } from '@/utils/apiError'

const router = useRouter()
const toast = useToast()
const confirm = useConfirm()
const workshops = ref<Workshop[]>([])
const mayManage = ref(false)
const state = ref<StateKind | null>('loading')
const settingsOpen = ref(false)
const editing = ref<Workshop | null>(null)

const openTotal = (w: Workshop) => w.stations.filter((s) => !s.is_done).reduce((n, s) => n + (s.open ?? 0), 0)
const overdueTotal = (w: Workshop) => w.stations.reduce((n, s) => n + (s.overdue ?? 0), 0)

async function load() {
  try {
    const { data } = await equipmentApi.workshops()
    workshops.value = data.workshops
    mayManage.value = data.may_manage
    state.value = null
  } catch (error) {
    state.value = stateForError(classifyApiError(error))
  }
}

function remove() {
  const w = editing.value
  if (!w) return
  confirm.require({
    header: `„${w.name}“ löschen?`,
    message: 'Die Werkstatt und ihre Aufträge werden gelöscht. Die Stücke bleiben unverändert.',
    acceptLabel: 'Löschen',
    rejectLabel: 'Abbrechen',
    acceptClass: 'p-button-danger',
    accept: async () => {
      try {
        await equipmentApi.deleteWorkshop(w.id, true)
        settingsOpen.value = false
        await load()
      } catch (error) {
        toast.add({ severity: 'error', summary: 'Nicht gelöscht', detail: getApiErrorMessage(error, 'Bitte erneut versuchen.'), life: 5000 })
      }
    },
  })
}

onMounted(load)
</script>

<style scoped>
.shops { display: grid; grid-template-columns: minmax(0, 1fr); gap: var(--jf-space-2); }
.muted { margin: 0; color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); }
.grid { margin: 0; display: grid; grid-template-columns: repeat(auto-fill, minmax(min(20rem, 100%), 1fr)); gap: var(--jf-space-2); }
.shop { padding: 0; display: grid; grid-template-rows: 1fr auto; border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-lg); background: var(--jf-color-card); overflow: hidden; }
.shop__link { display: grid; align-content: start; gap: var(--jf-space-1-5); padding: var(--jf-space-2); color: var(--jf-color-text); text-decoration: none; }
.shop__link:hover { background: var(--surface-hover); }
.shop__link:focus-visible { outline: var(--jf-focus-ring); outline-offset: -2px; }
.shop__head { display: flex; align-items: center; gap: var(--jf-space-1-5); }
.shop__icon { width: 2.75rem; height: 2.75rem; border-radius: var(--jf-radius-md); background: var(--jf-color-selected); color: var(--jf-color-primary); display: inline-flex; align-items: center; justify-content: center; font-size: 1.25rem; }
.shop__titles { display: grid; gap: 2px; min-width: 0; }
.shop__name { font-size: var(--jf-text-lg); font-weight: var(--jf-weight-bold); }
.flow { display: flex; flex-wrap: wrap; gap: var(--jf-space-1); }
.flow__step { flex: 1 1 5rem; display: grid; gap: 2px; padding: var(--jf-space-1); border-radius: var(--jf-radius-md); background: var(--jf-color-ground); min-width: 0; }
.flow__count { font-size: var(--jf-text-lg); font-weight: var(--jf-weight-bold); }
.flow__count--over { color: var(--jf-color-danger); }
.flow__step--done .flow__count { color: var(--jf-color-success); }
.flow__name { font-size: var(--jf-text-xs); color: var(--jf-color-text-muted); overflow-wrap: anywhere; }
.shop__foot { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: var(--jf-space-1); padding: var(--jf-space-1) var(--jf-space-2); border-top: 1px solid var(--jf-color-border); }
.over { color: var(--jf-color-danger); }
</style>

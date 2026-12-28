<template>
  <AppDialog :visible="visible" :header="form.id ? `${form.name || 'Werkstatt'} einrichten` : 'Neue Werkstatt'" :style="{ width: 'min(46rem, 96vw)' }" @update:visible="emit('update:visible', $event)">
    <form class="form" @submit.prevent="save">
      <div class="row">
        <label class="field"><span>Name</span><InputText v-model="form.name" maxlength="60" required /></label>
        <label class="field"><span>Beschreibung</span><InputText v-model="form.description" maxlength="200" /></label>
      </div>

      <fieldset class="block">
        <legend>Zuständig für</legend>
        <label class="field"><span>Gerätegruppen</span>
          <MultiSelect v-model="form.groups" :options="groups" option-label="name" option-value="code" placeholder="Gruppen wählen" display="chip" />
        </label>
        <label class="field"><span>Einzelne Artikel (haben Vorrang vor der Gruppe)</span>
          <MultiSelect v-model="form.articles" :options="articleOptions" option-label="label" option-value="id" option-group-label="group" option-group-children="items" placeholder="optional" display="chip" filter />
        </label>
        <small class="muted">Beispiel: Gruppe „Atemschutz“ zur Atemschutzwerkstatt, den Artikel „Atemluftflasche“ zur Flaschenfüllung.</small>
      </fieldset>

      <fieldset class="block">
        <legend>Stationen (Ablauf von links nach rechts)</legend>
        <ol class="stations">
          <li v-for="(s, i) in form.stations" :key="s.key" class="station">
            <span class="station__pos" aria-hidden="true">{{ i + 1 }}</span>
            <div class="station__body">
              <InputText v-model="s.name" maxlength="40" :aria-label="`Name der Station ${i + 1}`" required />
              <div class="station__opts">
                <label class="opt">
                  <Checkbox v-model="s.plan" binary :input-id="`plan-${s.key}`" />
                  <span>fällige Prüfungen der nächsten</span>
                  <InputNumber v-model="s.days" :min="0" :max="365" :disabled="!s.plan" input-class="days" :aria-label="`Tage für Station ${i + 1}`" />
                  <span>Tage hier einplanen</span>
                </label>
                <label class="opt">
                  <span>Status des Stücks:</span>
                  <Select v-model="s.asset_status" :options="statusOptions" option-label="label" option-value="value" :aria-label="`Status für Station ${i + 1}`" />
                </label>
                <label class="opt"><Checkbox v-model="s.is_done" binary :input-id="`done-${s.key}`" /><span>bedeutet „erledigt“</span></label>
              </div>
            </div>
            <span class="station__tools">
              <Button icon="pi pi-arrow-up" text rounded size="small" severity="secondary" :disabled="i === 0" :aria-label="`${s.name} nach vorn`" @click="moveStation(i, -1)" />
              <Button icon="pi pi-arrow-down" text rounded size="small" severity="secondary" :disabled="i === form.stations.length - 1" :aria-label="`${s.name} nach hinten`" @click="moveStation(i, 1)" />
              <Button icon="pi pi-trash" text rounded size="small" severity="secondary" :disabled="form.stations.length === 1" :aria-label="`${s.name} entfernen`" @click="form.stations.splice(i, 1)" />
            </span>
          </li>
        </ol>
        <Button label="Station hinzufügen" icon="pi pi-plus" text size="small" type="button" @click="addStation" />
        <small class="muted">Offene Aufträge einer entfernten Station wandern in die erste Station.</small>
      </fieldset>

      <div class="buttons">
        <Button v-if="form.id" label="Werkstatt löschen" text severity="danger" type="button" @click="emit('delete')" />
        <span class="spacer"></span>
        <Button label="Abbrechen" text severity="secondary" type="button" @click="emit('update:visible', false)" />
        <Button label="Speichern" type="submit" :loading="busy" />
      </div>
    </form>
  </AppDialog>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import Button from 'primevue/button'
import Checkbox from 'primevue/checkbox'
import AppDialog from '@/components/common/AppDialog.vue'
import InputNumber from 'primevue/inputnumber'
import InputText from 'primevue/inputtext'
import MultiSelect from 'primevue/multiselect'
import Select from 'primevue/select'
import { useToast } from 'primevue/usetoast'
import { equipmentApi } from '@/api/equipment'
import type { Article, AssetStatus, EquipmentGroup, Workshop } from '@/types/equipment'
import { getApiErrorMessage } from '@/utils/apiError'

const props = defineProps<{ visible: boolean; workshop?: Workshop | null }>()
const emit = defineEmits<{ 'update:visible': [value: boolean]; saved: [workshop: Workshop]; delete: [] }>()
const toast = useToast()
let counter = 0
type StationForm = { key: number; id?: number; name: string; plan: boolean; days: number | null; asset_status: '' | AssetStatus; is_done: boolean }
const fromWorkshop = (w?: Workshop | null) => ({
  id: w?.id,
  name: w?.name ?? '',
  description: w?.description ?? '',
  groups: [...(w?.groups ?? [])],
  articles: [...(w?.articles ?? [])],
  stations: (w?.stations ?? [
    { name: 'Annahme', auto_due_days: null, asset_status: '', is_done: false },
    { name: 'In Arbeit', auto_due_days: null, asset_status: 'workshop', is_done: false },
    { name: 'Erledigt', auto_due_days: null, asset_status: 'ready', is_done: true },
  ]).map<StationForm>((s) => ({ key: ++counter, id: s.id, name: s.name, plan: s.auto_due_days != null, days: s.auto_due_days ?? 30, asset_status: s.asset_status, is_done: s.is_done })),
})
const form = reactive(fromWorkshop(props.workshop))
const busy = ref(false)
const groups = ref<EquipmentGroup[]>([])
const articles = ref<Article[]>([])
const articleOptions = computed(() => {
  const map = new Map<string, { group: string; items: { id: number; label: string }[] }>()
  for (const a of articles.value) {
    if (!map.has(a.group)) map.set(a.group, { group: a.group_name, items: [] })
    map.get(a.group)!.items.push({ id: a.id, label: [a.name, a.model].filter(Boolean).join(' ') })
  }
  return [...map.values()]
})
const statusOptions = [
  { value: '', label: 'unverändert' },
  { value: 'workshop', label: 'In der Werkstatt' },
  { value: 'defect', label: 'Defekt' },
  { value: 'ready', label: 'Einsatzbereit' },
]

function addStation() {
  form.stations.push({ key: ++counter, name: '', plan: false, days: 30, asset_status: '', is_done: false })
}
function moveStation(index: number, delta: number) {
  const [item] = form.stations.splice(index, 1)
  form.stations.splice(index + delta, 0, item!)
}

async function save() {
  busy.value = true
  try {
    const { data } = await equipmentApi.saveWorkshop({
      id: form.id,
      name: form.name.trim(),
      description: form.description.trim(),
      groups: form.groups,
      articles: form.articles,
      stations: form.stations.map((s) => ({
        ...(s.id ? { id: s.id } : {}),
        name: s.name.trim(),
        auto_due_days: s.plan ? (s.days ?? 0) : null,
        asset_status: s.asset_status,
        is_done: s.is_done,
      })),
    })
    toast.add({ severity: 'success', summary: 'Werkstatt gespeichert', life: 2500 })
    emit('saved', data)
    emit('update:visible', false)
  } catch (error) {
    toast.add({ severity: 'error', summary: 'Nicht gespeichert', detail: getApiErrorMessage(error, 'Bitte erneut versuchen.'), life: 8000 })
  } finally {
    busy.value = false
  }
}

onMounted(async () => {
  const [g, a] = await Promise.all([equipmentApi.groups(), equipmentApi.articles()])
  groups.value = g.data
  articles.value = a.data
})
</script>

<style scoped>
.form { display: grid; gap: var(--jf-space-2); }
.row { display: grid; grid-template-columns: repeat(auto-fit, minmax(14rem, 1fr)); gap: var(--jf-space-1-5); }
.field { display: grid; gap: 4px; font-size: var(--jf-text-sm); font-weight: var(--jf-weight-semibold); min-width: 0; }
.field :deep(input), .field :deep(.p-multiselect), .field :deep(.p-select) { width: 100%; }
.block { margin: 0; padding: 0; border: 0; display: grid; gap: var(--jf-space-1); min-width: 0; }
.block legend { padding: 0; margin-bottom: var(--jf-space-1); font-size: var(--jf-text-xs); font-weight: var(--jf-weight-bold); letter-spacing: 0.06em; text-transform: uppercase; color: var(--jf-color-text-muted); }
.muted { color: var(--jf-color-text-muted); font-size: var(--jf-text-xs); }
.stations { list-style: none; margin: 0; padding: 0; display: grid; gap: var(--jf-space-1); }
.station { display: flex; gap: var(--jf-space-1); align-items: flex-start; padding: var(--jf-space-1); border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-md); }
.station__pos { flex: none; width: 1.75rem; height: 1.75rem; margin-top: 0.4rem; border-radius: 50%; background: var(--jf-color-ground); display: flex; align-items: center; justify-content: center; font-size: var(--jf-text-xs); font-weight: var(--jf-weight-bold); }
.station__body { flex: 1; min-width: 0; display: grid; gap: var(--jf-space-1); }
.station__body > :deep(input) { width: 100%; }
.station__opts { display: flex; flex-wrap: wrap; gap: var(--jf-space-1) var(--jf-space-2); font-size: var(--jf-text-sm); }
.opt { display: inline-flex; flex-wrap: wrap; align-items: center; gap: var(--jf-space-1); }
.opt :deep(.days) { width: 4.5rem; }
.station__tools { display: inline-flex; flex: none; }
.buttons { display: flex; flex-wrap: wrap; align-items: center; gap: var(--jf-space-1); }
.spacer { flex: 1; }
</style>

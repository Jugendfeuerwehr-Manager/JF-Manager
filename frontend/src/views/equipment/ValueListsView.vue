<template>
  <div class="md">
    <MasterdataNav />

    <section class="card lists" aria-labelledby="lists-title">
      <h2 id="lists-title">Auswahllisten</h2>
      <label class="search">
        <i class="pi pi-search" aria-hidden="true"></i>
        <input v-model="filter" type="search" placeholder="Liste suchen" aria-label="Liste suchen" />
      </label>
      <StateView v-if="state" :kind="state" @retry="loadLists" />
      <div v-for="section in sections" :key="section.name" class="section">
        <span class="section__title">{{ section.name }}</span>
        <button
          v-for="list in section.lists"
          :key="list.key"
          type="button"
          class="list"
          :aria-current="list.key === currentKey ? 'true' : undefined"
          @click="open(list.key)"
        >
          <span class="list__label">{{ list.label }}</span>
          <span class="muted">{{ list.count || '–' }}</span>
        </button>
      </div>
    </section>

    <section v-if="info" class="card values" aria-labelledby="values-title">
      <div>
        <h2 id="values-title">{{ info.label }}</h2>
        <p v-if="info.used_in" class="muted">Verwendet in: {{ info.used_in }}</p>
      </div>
      <form v-if="canChange" class="add" @submit.prevent="add">
        <InputText v-model="newValue" placeholder="Neuer Eintrag – Enter zum Hinzufügen" maxlength="200" aria-label="Neuer Eintrag" class="add__input" />
        <Button type="submit" label="Hinzufügen" :disabled="!newValue.trim()" :loading="busy" />
      </form>
      <p v-if="!values.length" class="muted">Die Liste ist leer.</p>
      <ol v-else class="entries">
        <li v-for="(entry, index) in values" :key="entry.id" class="entry">
          <template v-if="renaming === entry.id">
            <form class="rename" @submit.prevent="rename(entry)">
              <InputText v-model="renameValue" maxlength="200" :aria-label="`${entry.value} umbenennen`" class="rename__input" autofocus />
              <label v-if="entry.used" class="rename__apply"><Checkbox v-model="applyToAssets" binary :input-id="`apply-${entry.id}`" /><span>auch an {{ entry.used }} {{ entry.used === 1 ? 'Stück' : 'Stücken' }} ändern</span></label>
              <Button type="submit" label="Speichern" size="small" :loading="busy" />
              <Button label="Abbrechen" size="small" text severity="secondary" @click="renaming = null" />
            </form>
          </template>
          <template v-else>
            <span class="entry__value">{{ entry.value }}</span>
            <span v-if="entry.used" class="muted">{{ entry.used }}× verwendet</span>
            <span v-if="canChange" class="entry__tools">
              <Button icon="pi pi-arrow-up" text rounded size="small" severity="secondary" :disabled="index === 0" :aria-label="`${entry.value} nach oben`" @click="move(index, -1)" />
              <Button icon="pi pi-arrow-down" text rounded size="small" severity="secondary" :disabled="index === values.length - 1" :aria-label="`${entry.value} nach unten`" @click="move(index, 1)" />
              <Button icon="pi pi-pencil" text rounded size="small" severity="secondary" :aria-label="`${entry.value} umbenennen`" @click="startRename(entry)" />
              <Button icon="pi pi-times" text rounded size="small" severity="secondary" :aria-label="`${entry.value} entfernen`" @click="remove(entry)" />
            </span>
          </template>
        </li>
      </ol>
      <p class="hint">
        <strong>Umbenennen</strong> ändert auf Wunsch auch die Stücke mit dem alten Wert. <strong>Entfernen</strong> nimmt den Wert nur aus der Liste – vorhandene Stücke behalten ihn.
        Änderungen gehen auch an die Vorgabelisten in MP-FEUER.
      </p>
    </section>
    <section v-else class="card values values--empty"><p class="muted">Liste links wählen.</p></section>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import Button from 'primevue/button'
import Checkbox from 'primevue/checkbox'
import InputText from 'primevue/inputtext'
import { useConfirm } from 'primevue/useconfirm'
import { useToast } from 'primevue/usetoast'
import StateView, { stateForError, type StateKind } from '@/components/common/StateView.vue'
import MasterdataNav from '@/components/equipment/MasterdataNav.vue'
import { catalogsApi, type ValueListInfo, type ValueListValue } from '@/api/catalogs'
import { useAuthStore } from '@/stores/auth'
import { classifyApiError, getApiErrorMessage } from '@/utils/apiError'

const route = useRoute()
const router = useRouter()
const toast = useToast()
const confirm = useConfirm()
const auth = useAuthStore()
const canChange = computed(() => auth.hasPerm('catalogs.change_valuelistentry'))

const state = ref<StateKind | null>('loading')
const lists = ref<ValueListInfo[]>([])
const filter = ref('')
const currentKey = ref<string | null>(typeof route.query.liste === 'string' ? route.query.liste : null)
const info = ref<ValueListInfo | null>(null)
const values = ref<ValueListValue[]>([])
const newValue = ref('')
const busy = ref(false)
const renaming = ref<number | null>(null)
const renameValue = ref('')
const applyToAssets = ref(true)

const sections = computed(() => {
  const needle = filter.value.trim().toLocaleLowerCase('de')
  const bySection = new Map<string, ValueListInfo[]>()
  for (const list of lists.value) {
    if (needle && !list.label.toLocaleLowerCase('de').includes(needle)) continue
    if (!needle && !list.count && list.section === 'Weitere') continue
    bySection.set(list.section, [...(bySection.get(list.section) ?? []), list])
  }
  return [...bySection.entries()].map(([name, items]) => ({ name, lists: items }))
})

async function loadLists() {
  state.value = 'loading'
  try {
    lists.value = (await catalogsApi.lists()).data
    state.value = null
    if (currentKey.value) await open(currentKey.value)
  } catch (error) {
    state.value = stateForError(classifyApiError(error))
  }
}
async function open(key: string) {
  currentKey.value = key
  renaming.value = null
  void router.replace({ query: { liste: key } })
  const { data } = await catalogsApi.values(key)
  info.value = data.list
  values.value = data.values
}
function bumpCount(delta: number) {
  const list = lists.value.find((l) => l.key === currentKey.value)
  if (list) list.count = (list.count ?? 0) + delta
}

async function add() {
  if (!currentKey.value || !newValue.value.trim()) return
  busy.value = true
  try {
    const { data } = await catalogsApi.add(currentKey.value, newValue.value.trim())
    values.value.push({ ...data, used: null })
    bumpCount(1)
    newValue.value = ''
  } catch (error) {
    toast.add({ severity: 'error', summary: 'Nicht hinzugefügt', detail: getApiErrorMessage(error, 'Bitte erneut versuchen.'), life: 4000 })
  } finally {
    busy.value = false
  }
}
function startRename(entry: ValueListValue) {
  renaming.value = entry.id
  renameValue.value = entry.value
  applyToAssets.value = true
}
async function rename(entry: ValueListValue) {
  busy.value = true
  try {
    const { data } = await catalogsApi.rename(entry.id, renameValue.value.trim(), applyToAssets.value && Boolean(entry.used))
    entry.value = data.value
    renaming.value = null
    toast.add({ severity: 'success', summary: 'Umbenannt', detail: data.assets_changed ? `${data.assets_changed} Stücke angepasst` : undefined, life: 2500 })
  } catch (error) {
    toast.add({ severity: 'error', summary: 'Nicht umbenannt', detail: getApiErrorMessage(error, 'Bitte erneut versuchen.'), life: 4000 })
  } finally {
    busy.value = false
  }
}
async function move(index: number, delta: number) {
  const next = [...values.value]
  const [entry] = next.splice(index, 1)
  if (!entry) return
  next.splice(index + delta, 0, entry)
  values.value = next
  try {
    await catalogsApi.reorder(next.map((v) => v.id))
  } catch {
    toast.add({ severity: 'error', summary: 'Reihenfolge nicht gespeichert', life: 3000 })
  }
}
function remove(entry: ValueListValue) {
  confirm.require({
    header: 'Eintrag entfernen?',
    message: `„${entry.value}“ wird aus der Liste genommen${entry.used ? ` – die ${entry.used} Stücke behalten den Wert` : ''}.`,
    icon: 'pi pi-trash',
    acceptLabel: 'Entfernen',
    rejectLabel: 'Abbrechen',
    accept: async () => {
      try {
        await catalogsApi.remove(entry.id)
        values.value = values.value.filter((v) => v.id !== entry.id)
        bumpCount(-1)
      } catch (error) {
        toast.add({ severity: 'error', summary: 'Nicht entfernt', detail: getApiErrorMessage(error, 'Bitte erneut versuchen.'), life: 4000 })
      }
    },
  })
}

onMounted(loadLists)
</script>

<style scoped>
.md { display: grid; grid-template-columns: minmax(0, 1fr); gap: var(--jf-space-2); align-items: start; }
@media (min-width: 1000px) { .md { grid-template-columns: 13rem minmax(16rem, 22rem) minmax(0, 1fr); } }
.card { display: grid; gap: var(--jf-space-1-5); padding: var(--jf-space-2); border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-lg); background: var(--jf-color-card); min-width: 0; }
.card h2 { margin: 0; font-size: var(--jf-text-lg); }
.muted { margin: 0; color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); }
.search { display: flex; align-items: center; gap: var(--jf-space-1); min-height: 2.5rem; padding: 0 var(--jf-space-1); border: 1px solid var(--p-form-field-border-color); border-radius: var(--jf-radius-md); color: var(--jf-color-text-muted); }
.search input { flex: 1; min-width: 0; border: 0; background: transparent; color: var(--jf-color-text); font: inherit; font-size: var(--jf-text-sm); }
.search input:focus { outline: 0; }
.search:focus-within { outline: var(--jf-focus-ring); outline-offset: 2px; }
.section { display: grid; gap: 2px; }
.section__title { padding: var(--jf-space-0-5) var(--jf-space-1); font-size: var(--jf-text-xs); font-weight: var(--jf-weight-bold); letter-spacing: 0.08em; text-transform: uppercase; color: var(--jf-color-text-muted); }
.list { display: flex; align-items: center; gap: var(--jf-space-1); min-height: 2.5rem; padding: 0 var(--jf-space-1); border: 0; border-radius: var(--jf-radius-md); background: none; color: var(--jf-color-text); font: inherit; font-size: var(--jf-text-sm); text-align: left; cursor: pointer; }
.list:hover { background: var(--surface-hover); }
.list[aria-current='true'] { background: var(--jf-color-selected); color: var(--jf-color-selected-text, var(--jf-color-primary)); font-weight: var(--jf-weight-semibold); }
.list:focus-visible { outline: var(--jf-focus-ring); outline-offset: -2px; }
.list__label { flex: 1; }
.values--empty { min-height: 12rem; align-content: center; justify-items: center; }
.add { display: flex; gap: var(--jf-space-1); }
.add__input { flex: 1; min-width: 0; }
.entries { list-style: none; margin: 0; padding: 0; }
.entry { display: flex; flex-wrap: wrap; align-items: center; gap: var(--jf-space-1); min-height: 3rem; border-top: 1px solid var(--jf-color-border); }
.entry__value { flex: 1; min-width: 8rem; font-size: var(--jf-text-sm); }
.entry__tools { display: inline-flex; }
.rename { flex: 1; display: flex; flex-wrap: wrap; align-items: center; gap: var(--jf-space-1); padding: var(--jf-space-1) 0; }
.rename__input { flex: 1 1 14rem; }
.rename__apply { display: inline-flex; align-items: center; gap: var(--jf-space-1); font-size: var(--jf-text-sm); }
.hint { margin: 0; padding: var(--jf-space-1-5); border-radius: var(--jf-radius-md); background: var(--jf-color-ground); font-size: var(--jf-text-sm); color: var(--jf-color-text-muted); }
</style>

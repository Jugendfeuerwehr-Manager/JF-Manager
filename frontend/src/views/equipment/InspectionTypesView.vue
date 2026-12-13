<template>
  <div class="md">
    <MasterdataNav />

    <section class="card list" aria-labelledby="types-title">
      <div class="list__head">
        <h2 id="types-title">Prüfarten</h2>
        <Button v-if="canAdd" label="Prüfart" icon="pi pi-plus" size="small" @click="startNew" />
      </div>
      <div class="chips" role="group" aria-label="Gerätegruppe">
        <button v-for="group in groups" :key="group.code" type="button" class="chip" :aria-pressed="group.code === groupCode" @click="pickGroup(group.code)">
          {{ group.name }}
        </button>
      </div>
      <StateView v-if="state" :kind="state" @retry="load" />
      <p v-else-if="!typesOfGroup.length" class="muted">Für diese Gerätegruppe gibt es noch keine Prüfart.</p>
      <ul v-else class="types">
        <li v-for="type in typesOfGroup" :key="type.id">
          <button type="button" class="type" :aria-current="type.id === form.id ? 'true' : undefined" @click="pick(type)">
            <span class="type__text">
              <span class="type__name">{{ type.name }}</span>
              <span class="muted"><span class="mono">{{ type.code }}</span> · {{ type.interval || 'nach Gebrauch' }} · {{ type.checklist.length ? `${type.checklist.length} Prüfpunkte` : 'ohne Vorlage' }}<template v-if="type.articles?.length"> · {{ type.articles.length === 1 ? '1 Artikel' : `${type.articles.length} Artikel` }}</template></span>
            </span>
            <span class="muted">{{ type.used_assets ? `an ${type.used_assets} Stücken` : '' }}</span>
          </button>
        </li>
      </ul>
    </section>

    <section v-if="editing" class="card editor" aria-labelledby="editor-title">
      <div class="editor__head">
        <h2 id="editor-title">{{ form.id ? form.name || 'Prüfart' : 'Neue Prüfart' }}</h2>
        <span class="muted">{{ groupName }} · wird mit MPF abgeglichen</span>
      </div>
      <form class="editor__form" @submit.prevent="save">
        <div class="grid">
          <label class="field"><span>Kurzname</span>
            <InputText v-model="form.code" maxlength="10" class="mono-input" :invalid="!!errors.code" />
            <small v-if="errors.code" class="error">{{ errors.code }}</small>
          </label>
          <label class="field field--wide"><span>Bezeichnung</span>
            <InputText v-model="form.name" maxlength="40" :invalid="!!errors.name" />
            <small v-if="errors.name" class="error">{{ errors.name }}</small>
            <small v-else-if="form.name.length >= 32" class="muted">{{ form.name.length }}/40 Zeichen (MPF)</small>
          </label>
          <label class="field"><span>Art</span>
            <Select v-model="form.kind" :options="kindOptions" option-label="label" option-value="value" />
          </label>
          <div class="field"><span id="interval-label">Intervall</span>
            <div class="interval" role="group" aria-labelledby="interval-label">
              <InputNumber v-if="form.interval_unit" v-model="form.interval_value" :min="1" :max="120" :use-grouping="false" input-id="interval-value" aria-label="Anzahl" />
              <Select v-model="form.interval_unit" :options="unitOptions" option-label="label" option-value="value" aria-label="Einheit" />
            </div>
            <small v-if="errors.interval_value" class="error">{{ errors.interval_value }}</small>
          </div>
          <div class="field field--wide"><span id="articles-label">Geeignet für Artikel</span>
            <MultiSelect
              v-model="form.articles"
              :options="articlesOfGroup"
              option-label="label"
              option-value="id"
              filter
              display="chip"
              :placeholder="articlesOfGroup.length ? 'Alle Artikel der Gruppe' : 'Keine Artikel angelegt'"
              :disabled="!articlesOfGroup.length"
              aria-labelledby="articles-label"
            />
            <small v-if="errors.articles" class="error">{{ errors.articles }}</small>
            <small v-else class="muted">Leer = für alle Stücke der Gruppe. Nur im JF Manager; MPF kennt keine Artikel.</small>
          </div>
        </div>

        <div class="checklist">
          <div class="checklist__main">
            <h3>Prüfvorlage</h3>
            <p class="muted">Was beim Prüfen abgefragt wird. Messwerte außerhalb von Min/Max werden beim Prüfen rot markiert.</p>
            <ol v-if="form.checklist.length" class="points">
              <li v-for="(point, index) in form.checklist" :key="point.key" class="point">
                <span class="point__pos" aria-hidden="true">{{ index + 1 }}</span>
                <InputText v-model="point.label" placeholder="Prüfpunkt" :aria-label="`Prüfpunkt ${index + 1}`" class="point__label" />
                <Select v-model="point.kind" :options="pointKinds" option-label="label" option-value="value" :aria-label="`Art von Prüfpunkt ${index + 1}`" class="point__kind" />
                <template v-if="point.kind === 'numeric'">
                  <InputText v-model="point.unit" maxlength="10" placeholder="Einheit" :aria-label="`Einheit von Prüfpunkt ${index + 1}`" class="point__small" />
                  <InputText v-model="point.min" placeholder="Min" inputmode="decimal" :aria-label="`Minimum von Prüfpunkt ${index + 1}`" class="point__small" />
                  <InputText v-model="point.max" placeholder="Max" inputmode="decimal" :aria-label="`Maximum von Prüfpunkt ${index + 1}`" class="point__small" />
                </template>
                <span class="point__tools">
                  <Button icon="pi pi-arrow-up" text rounded size="small" severity="secondary" :disabled="index === 0" :aria-label="`Prüfpunkt ${index + 1} nach oben`" @click="move(index, -1)" />
                  <Button icon="pi pi-arrow-down" text rounded size="small" severity="secondary" :disabled="index === form.checklist.length - 1" :aria-label="`Prüfpunkt ${index + 1} nach unten`" @click="move(index, 1)" />
                  <Button icon="pi pi-times" text rounded size="small" severity="secondary" :aria-label="`Prüfpunkt ${index + 1} entfernen`" @click="form.checklist.splice(index, 1)" />
                </span>
              </li>
            </ol>
            <p v-else class="muted">Ohne Vorlage wird nur „bestanden / Mängel“ erfasst.</p>
            <Button label="Prüfpunkt" icon="pi pi-plus" size="small" severity="secondary" outlined @click="addPoint" />
            <small v-if="errors.checklist" class="error">{{ errors.checklist }}</small>
          </div>

          <figure class="preview" aria-label="Vorschau am Handy">
            <figcaption>So sieht es beim Prüfen aus</figcaption>
            <div class="phone">
              <strong class="phone__title">{{ form.name || 'Prüfart' }}</strong>
              <div v-for="point in form.checklist" :key="point.key" class="phone__point">
                <span class="phone__label">{{ point.label || 'Prüfpunkt' }}<template v-if="point.kind === 'numeric' && (point.min || point.max)"> <span class="muted">({{ [point.min, point.max].filter(Boolean).join(' – ') }})</span></template></span>
                <span v-if="point.kind === 'boolean'" class="phone__yesno"><span>Ja</span><span>Nein</span></span>
                <span v-else class="phone__input">{{ point.kind === 'numeric' ? point.unit : '…' }}</span>
              </div>
              <span class="phone__buttons"><span class="phone__ok">Bestanden</span><span class="phone__bad">Mängel</span></span>
            </div>
          </figure>
        </div>

        <div class="editor__buttons">
          <Button v-if="form.id && canDelete" label="Löschen" severity="danger" text :disabled="!!current?.used_inspections" :title="current?.used_inspections ? 'Schon verwendet – bleibt für den Verlauf erhalten' : undefined" @click="remove" />
          <span class="muted editor__usage">{{ current?.used_assets ? `Gilt für ${current.used_assets} Stücke ab der nächsten Prüfung` : '' }}</span>
          <Button label="Verwerfen" text severity="secondary" :disabled="!dirty" @click="discard" />
          <Button type="submit" label="Speichern" icon="pi pi-check" :disabled="!dirty || !canSave" :loading="busy" />
        </div>
      </form>
    </section>
    <section v-else class="card editor editor--empty">
      <p class="muted">Prüfart links wählen oder eine neue anlegen.</p>
    </section>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import Button from 'primevue/button'
import InputNumber from 'primevue/inputnumber'
import InputText from 'primevue/inputtext'
import MultiSelect from 'primevue/multiselect'
import Select from 'primevue/select'
import { useConfirm } from 'primevue/useconfirm'
import { useToast } from 'primevue/usetoast'
import { isAxiosError } from 'axios'
import StateView, { stateForError, type StateKind } from '@/components/common/StateView.vue'
import MasterdataNav from '@/components/equipment/MasterdataNav.vue'
import { equipmentApi } from '@/api/equipment'
import { useAuthStore } from '@/stores/auth'
import type { Article, EquipmentGroup, InspectionTypeRecord } from '@/types/equipment'
import { classifyApiError, getApiErrorMessage } from '@/utils/apiError'

interface PointForm { key: number; label: string; kind: 'numeric' | 'boolean' | 'text'; unit: string; min: string; max: string; decimals: number | null }
interface TypeForm {
  id: number | null
  code: string
  name: string
  kind: 'inspection' | 'cleaning' | 'repair'
  interval_value: number | null
  interval_unit: InspectionTypeRecord['interval_unit']
  checklist: PointForm[]
  articles: number[]
}

const auth = useAuthStore()
const toast = useToast()
const confirm = useConfirm()
const canAdd = computed(() => auth.hasPerm('equipment.add_inspectiontype'))
const canChange = computed(() => auth.hasPerm('equipment.change_inspectiontype'))
const canDelete = computed(() => auth.hasPerm('equipment.delete_inspectiontype'))

const state = ref<StateKind | null>('loading')
const groups = ref<EquipmentGroup[]>([])
const types = ref<InspectionTypeRecord[]>([])
const groupCode = ref('GAS')
const editing = ref(false)
const busy = ref(false)
const errors = reactive<Record<string, string>>({})
let nextKey = 1

const empty = (): TypeForm => ({ id: null, code: '', name: '', kind: 'inspection', interval_value: 12, interval_unit: 'month', checklist: [], articles: [] })
const articles = ref<Article[]>([])
const articlesOfGroup = computed(() =>
  articles.value
    .filter((a) => a.group === groupCode.value)
    .map((a) => ({ id: a.id, label: [a.name, a.model].filter(Boolean).join(' ') }))
)
const form = reactive<TypeForm>(empty())
const snapshot = ref('')

const kindOptions = [
  { value: 'inspection', label: 'Prüfung' },
  { value: 'cleaning', label: 'Reinigung' },
]
const unitOptions = [
  { value: 'month', label: 'Monate' },
  { value: 'year', label: 'Jahre' },
  { value: 'week', label: 'Wochen' },
  { value: 'day', label: 'Tage' },
  { value: '', label: 'nach Gebrauch' },
]
const pointKinds = [
  { value: 'boolean', label: 'Ja/Nein' },
  { value: 'numeric', label: 'Messwert' },
  { value: 'text', label: 'Text' },
]

const typesOfGroup = computed(() => types.value.filter((t) => t.group === groupCode.value))
const groupName = computed(() => groups.value.find((g) => g.code === groupCode.value)?.name ?? groupCode.value)
const current = computed(() => types.value.find((t) => t.id === form.id) ?? null)
const serialize = () => JSON.stringify({ ...form, checklist: form.checklist.map(({ key: _key, ...rest }) => rest) })
const dirty = computed(() => editing.value && serialize() !== snapshot.value)
const canSave = computed(() => (form.id ? canChange.value : canAdd.value))

async function load() {
  state.value = 'loading'
  try {
    const [g, t, a] = await Promise.all([equipmentApi.groups(), equipmentApi.types(), equipmentApi.articles().catch(() => ({ data: [] as Article[] }))])
    groups.value = g.data
    types.value = t.data
    articles.value = a.data
    if (!groups.value.some((x) => x.code === groupCode.value)) groupCode.value = groups.value[0]?.code ?? ''
    state.value = null
  } catch (error) {
    state.value = stateForError(classifyApiError(error))
  }
}

function fill(type: InspectionTypeRecord | null) {
  for (const key of Object.keys(errors)) delete errors[key]
  Object.assign(form, empty())
  if (type) {
    Object.assign(form, {
      id: type.id,
      code: type.code,
      name: type.name,
      kind: type.kind,
      interval_value: type.interval_value,
      interval_unit: type.interval_unit,
      articles: [...(type.articles ?? [])],
      checklist: type.checklist.map((p) => ({
        key: nextKey++,
        label: p.label,
        kind: p.kind === 'numeric' || p.kind === 'boolean' ? p.kind : 'text',
        unit: p.unit ?? '',
        min: (p.min ?? '').replace('.', ','),
        max: (p.max ?? '').replace('.', ','),
        decimals: p.decimals ?? null,
      })),
    })
  }
  editing.value = true
  snapshot.value = serialize()
}

function guard(action: () => void) {
  if (!dirty.value) return action()
  confirm.require({
    header: 'Änderungen verwerfen?',
    message: 'Die Änderungen an dieser Prüfart sind noch nicht gespeichert.',
    icon: 'pi pi-exclamation-triangle',
    acceptLabel: 'Verwerfen',
    rejectLabel: 'Weiter bearbeiten',
    accept: action,
  })
}
function pick(type: InspectionTypeRecord) {
  guard(() => fill(type))
}
function pickGroup(code: string) {
  guard(() => {
    groupCode.value = code
    editing.value = false
  })
}
function startNew() {
  guard(() => fill(null))
}
function discard() {
  fill(current.value)
}

function addPoint() {
  form.checklist.push({ key: nextKey++, label: '', kind: 'boolean', unit: '', min: '', max: '', decimals: null })
}
function move(index: number, delta: number) {
  const [point] = form.checklist.splice(index, 1)
  if (point) form.checklist.splice(index + delta, 0, point)
}

async function save() {
  for (const key of Object.keys(errors)) delete errors[key]
  busy.value = true
  try {
    const payload = {
      id: form.id ?? undefined,
      group: groupCode.value,
      code: form.code.trim(),
      name: form.name.trim(),
      kind: form.kind,
      interval_value: form.interval_unit ? form.interval_value : null,
      interval_unit: form.interval_unit,
      articles: form.articles,
      checklist: form.checklist.map((p) => ({
        label: p.label,
        kind: p.kind,
        unit: p.unit,
        min: p.min.replace(',', '.'),
        max: p.max.replace(',', '.'),
        decimals: p.decimals,
      })),
    }
    const { data } = await equipmentApi.saveType(payload as Partial<InspectionTypeRecord>)
    const index = types.value.findIndex((t) => t.id === data.id)
    if (index >= 0) types.value[index] = { ...types.value[index], ...data }
    else types.value.push(data)
    fill(types.value.find((t) => t.id === data.id) ?? data)
    toast.add({ severity: 'success', summary: 'Prüfart gespeichert', detail: 'Wird an MPF übertragen.', life: 2500 })
  } catch (error) {
    const data = isAxiosError(error) ? error.response?.data : null
    if (data && typeof data === 'object' && !Array.isArray(data)) {
      for (const [key, value] of Object.entries(data as Record<string, unknown>)) errors[key] = Array.isArray(value) ? String(value[0]) : String(value)
    }
    toast.add({ severity: 'error', summary: 'Nicht gespeichert', detail: getApiErrorMessage(error, 'Bitte Eingaben prüfen.'), life: 5000 })
  } finally {
    busy.value = false
  }
}

function remove() {
  if (!form.id) return
  const id = form.id
  confirm.require({
    header: 'Prüfart löschen?',
    message: `„${form.name}“ wird auch in MPF gelöscht.`,
    icon: 'pi pi-trash',
    acceptLabel: 'Löschen',
    rejectLabel: 'Abbrechen',
    accept: async () => {
      try {
        await equipmentApi.deleteType(id)
        types.value = types.value.filter((t) => t.id !== id)
        editing.value = false
        toast.add({ severity: 'success', summary: 'Prüfart gelöscht', life: 2500 })
      } catch (error) {
        toast.add({ severity: 'error', summary: 'Nicht gelöscht', detail: getApiErrorMessage(error, 'Bitte erneut versuchen.'), life: 5000 })
      }
    },
  })
}

onMounted(load)
</script>

<style scoped>
.md { display: grid; grid-template-columns: minmax(0, 1fr); gap: var(--jf-space-2); align-items: start; }
@media (min-width: 1000px) { .md { grid-template-columns: 13rem minmax(18rem, 24rem) minmax(0, 1fr); } }
.card { display: grid; gap: var(--jf-space-1-5); padding: var(--jf-space-2); border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-lg); background: var(--jf-color-card); min-width: 0; }
.card h2 { margin: 0; font-size: var(--jf-text-lg); }
.card h3 { margin: 0; font-size: var(--jf-text-md); }
.muted { margin: 0; color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); }
.mono { font-family: ui-monospace, Consolas, monospace; }
.list__head, .editor__head { display: flex; flex-wrap: wrap; align-items: baseline; justify-content: space-between; gap: var(--jf-space-1); }
.chips { display: flex; flex-wrap: wrap; gap: 6px; }
.chip { min-height: 2.25rem; padding: 0 var(--jf-space-1-5); border: 1px solid var(--jf-color-border); border-radius: 999px; background: var(--jf-color-card); color: var(--jf-color-text); font: inherit; font-size: var(--jf-text-sm); cursor: pointer; }
.chip[aria-pressed='true'] { border-color: var(--jf-color-primary); background: var(--jf-color-selected); color: var(--jf-color-primary); font-weight: var(--jf-weight-semibold); }
.chip:focus-visible { outline: var(--jf-focus-ring); outline-offset: 2px; }
.types { list-style: none; margin: 0; padding: 0; }
.type { width: 100%; display: flex; align-items: center; gap: var(--jf-space-1); min-height: 3.5rem; padding: var(--jf-space-1); border: 0; border-top: 1px solid var(--jf-color-border); background: none; color: var(--jf-color-text); font: inherit; text-align: left; cursor: pointer; }
.type[aria-current='true'] { background: var(--jf-color-selected); }
.type:focus-visible { outline: var(--jf-focus-ring); outline-offset: -2px; }
.type__text { flex: 1; display: grid; gap: 2px; min-width: 0; }
.type__name { font-weight: var(--jf-weight-semibold); }
.editor--empty { min-height: 12rem; align-content: center; justify-items: center; }
.editor__form { display: grid; gap: var(--jf-space-2); }
.grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(min(11rem, 100%), 1fr)); gap: var(--jf-space-1-5); }
.field { display: grid; gap: 4px; align-content: start; font-size: var(--jf-text-sm); font-weight: var(--jf-weight-semibold); }
.field--wide { grid-column: span 2; }
.field :deep(input), .field :deep(.p-select) { width: 100%; }
.mono-input :deep(input), .mono-input { font-family: ui-monospace, Consolas, monospace; }
.interval { display: flex; gap: var(--jf-space-1); }
.interval :deep(.p-inputnumber) { width: 5rem; flex: none; }
.interval :deep(.p-inputnumber input) { width: 100%; }
.error { color: var(--jf-color-danger); font-weight: var(--jf-weight-regular, 400); font-size: var(--jf-text-xs); }
.checklist { display: flex; flex-wrap: wrap; gap: var(--jf-space-2); align-items: flex-start; }
.checklist__main { flex: 999 1 26rem; min-width: 0; display: grid; gap: var(--jf-space-1); justify-items: start; }
.points { list-style: none; margin: 0; padding: 0; display: grid; gap: var(--jf-space-1); width: 100%; }
.point { display: flex; flex-wrap: wrap; align-items: center; gap: var(--jf-space-1); padding: var(--jf-space-1); border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-md); }
.point__pos { width: 1.5rem; text-align: center; font-weight: var(--jf-weight-bold); color: var(--jf-color-text-muted); }
.point__label { flex: 1 1 12rem; min-width: 0; }
.point__kind { width: 9rem; }
.point__small { width: 5.5rem; }
.point__tools { display: inline-flex; margin-left: auto; }
.preview { flex: 1 1 14rem; max-width: 16rem; margin: 0; display: grid; gap: var(--jf-space-1); }
.preview figcaption { font-size: var(--jf-text-xs); font-weight: var(--jf-weight-bold); letter-spacing: 0.06em; text-transform: uppercase; color: var(--jf-color-text-muted); }
.phone { display: grid; gap: var(--jf-space-1); padding: var(--jf-space-1-5); border: 6px solid var(--jf-color-text); border-radius: 24px; background: var(--jf-color-ground); }
.phone__title { font-size: var(--jf-text-sm); }
.phone__point { display: grid; gap: 4px; padding: var(--jf-space-1); border-radius: var(--jf-radius-md); background: var(--jf-color-card); font-size: var(--jf-text-xs); }
.phone__label { font-weight: var(--jf-weight-semibold); }
.phone__input { min-height: 1.75rem; display: flex; align-items: center; justify-content: flex-end; padding: 0 var(--jf-space-1); border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-sm, 4px); color: var(--jf-color-text-muted); }
.phone__yesno { display: grid; grid-template-columns: 1fr 1fr; gap: 4px; }
.phone__yesno span { min-height: 1.75rem; display: flex; align-items: center; justify-content: center; border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-sm, 4px); }
.phone__buttons { display: grid; grid-template-columns: 1fr 1fr; gap: 4px; font-size: var(--jf-text-xs); font-weight: var(--jf-weight-bold); }
.phone__ok { min-height: 2rem; display: flex; align-items: center; justify-content: center; border-radius: var(--jf-radius-md); background: var(--jf-color-success-surface); color: var(--jf-color-success); border: 1px solid var(--jf-color-success); }
.phone__bad { min-height: 2rem; display: flex; align-items: center; justify-content: center; border-radius: var(--jf-radius-md); border: 1px solid var(--jf-color-danger); color: var(--jf-color-danger); }
.editor__buttons { display: flex; flex-wrap: wrap; align-items: center; gap: var(--jf-space-1); }
.editor__usage { margin-right: auto; }
</style>

<template>
  <AppDialog
    :visible="visible"
    :header="header"
    :style="{ width: 'min(46rem, 96vw)' }"
    :breakpoints="{ '640px': '100vw' }"
    @update:visible="emit('update:visible', $event)"
  >
    <form :id="formId" class="edit" novalidate @submit.prevent="save(false)">
      <p v-if="mode === 'copy' && template" class="lead">
        Übernimmt alles von <strong>{{ template.name }}</strong><template v-if="template.number"> {{ template.number }}</template> –
        nur die Kennungen sind leer.
      </p>
      <p v-if="createdNames.length" class="created" aria-live="polite">
        <i class="pi pi-check-circle" aria-hidden="true"></i>
        {{ createdNames.length }} angelegt: {{ createdNames.slice(-3).join(', ') }}<template v-if="createdNames.length > 3"> …</template>
      </p>

      <fieldset class="block">
        <legend>Was ist es?</legend>
        <div class="grid">
          <label v-if="mode === 'new'" class="field">
            <span>Gerätegruppe <em aria-hidden="true">*</em></span>
            <Select v-model="groupCode" :options="groups" option-label="name" option-value="code" placeholder="Wählen" :invalid="!!errors.group" />
            <small v-if="errors.group" class="error">{{ errors.group }}</small>
          </label>
          <label v-if="mode === 'new' && departments.length > 1" class="field">
            <span>Abteilung <em aria-hidden="true">*</em></span>
            <Select v-model="departmentId" :options="departments" option-label="name" option-value="id" placeholder="Wählen" />
          </label>
          <label class="field field--wide">
            <span>Bezeichnung <em aria-hidden="true">*</em></span>
            <InputText ref="nameInput" v-model="form.name" :maxlength="MPF_LIMITS.name" :invalid="!!errors.name" :list="`${formId}-name`" autocomplete="off" required />
            <small v-if="errors.name" class="error">{{ errors.name }}</small>
            <small v-else-if="limitHint('name', form.name)" class="hint">{{ limitHint('name', form.name) }} Zeichen (MPF)</small>
          </label>
          <label v-for="f in describeFields" :key="f.key" class="field">
            <span>{{ f.label }}</span>
            <InputText v-model="form[f.key] as string" :maxlength="MPF_LIMITS[f.key]" :list="LIST_COLUMN[f.key] ? `${formId}-${f.key}` : undefined" autocomplete="off" />
            <small v-if="limitHint(f.key, form[f.key] as string)" class="hint">{{ limitHint(f.key, form[f.key] as string) }}</small>
          </label>
          <!-- Adressbuch: Hersteller und Lieferant verknüpfen (MPF *_HERSTELLER_INDEX / *_LIEFERANT_INDEX) -->
          <label v-if="mode === 'edit' && !isVehicle && contactOptions.length" class="field">
            <span>Hersteller im Adressbuch</span>
            <Select v-model="manufacturerContact" :options="contactOptions" option-label="label" option-value="id" filter placeholder="Wählen" show-clear @change="onMakerPicked" />
          </label>
          <label v-if="mode === 'edit' && supplierOptions.length" class="field">
            <span>Lieferant</span>
            <Select v-model="supplierContact" :options="supplierOptions" option-label="label" option-value="id" filter placeholder="Wählen" show-clear />
          </label>
        </div>
      </fieldset>

      <fieldset class="block">
        <legend>Kennung</legend>
        <div class="grid">
          <label v-for="f in idFields" :key="f.key" class="field">
            <span>{{ f.label }}</span>
            <InputText
              :ref="(el) => setIdRef(f.key, el)"
              v-model="form[f.key] as string"
              :maxlength="MPF_LIMITS[f.key]"
              :inputmode="f.key === 'barcode' ? 'numeric' : undefined"
              autocomplete="off"
              :invalid="!!errors[f.key]"
            />
            <small v-if="errors[f.key]" class="error">{{ errors[f.key] }}</small>
            <small v-else-if="f.key === 'barcode' && mode !== 'edit'" class="hint">Handscanner: ins Feld klicken und scannen</small>
          </label>
        </div>
      </fieldset>

      <fieldset v-if="!isVehicle" class="block">
        <legend>Wo ist es?</legend>
        <div class="grid">
          <label class="field">
            <span>Lagerplatz / Standort</span>
            <InputText v-model="form.location" :maxlength="MPF_LIMITS.location" placeholder="Lagerplatz wählen oder eingeben" :list="`${formId}-location`" autocomplete="off" />
          </label>
          <label class="field">
            <span>Auf Fahrzeug</span>
            <Select v-model="form.vehicle" :options="vehicles" option-label="label" option-value="id" placeholder="Kein Fahrzeug" show-clear />
          </label>
          <label v-if="form.vehicle" class="field">
            <span>Geräteraum</span>
            <InputText v-model="form.compartment" :maxlength="MPF_LIMITS.compartment" placeholder="z. B. G3" />
          </label>
        </div>
        <p v-if="mode === 'edit' && template?.member && form.vehicle && form.vehicle !== template.vehicle?.id" class="hint hint--warn">
          <i class="pi pi-info-circle" aria-hidden="true"></i> Verladen beendet die Ausgabe an {{ template.member.name }}.
        </p>
      </fieldset>

      <details class="block more" :open="moreOpen">
        <summary>Lebenslauf und Bemerkung</summary>
        <div class="grid">
          <label v-if="!isPsa" class="field">
            <span>Baujahr</span>
            <InputNumber v-model="form.built_year" :use-grouping="false" :min="1900" :max="2100" input-id="built-year" />
          </label>
          <label class="field">
            <span>Kaufdatum</span>
            <InputText v-model="form.purchase_date" type="date" />
          </label>
          <label class="field">
            <span>In Dienst seit</span>
            <InputText v-model="form.in_service_since" type="date" />
          </label>
          <label class="field">
            <span>Aussonderung spätestens</span>
            <InputText v-model="form.retire_by" type="date" />
          </label>
          <label v-if="isPsa" class="field">
            <span>Aussonderung nach Wäschen</span>
            <InputNumber v-model="form.max_washes" :use-grouping="false" :min="1" input-id="max-washes" />
          </label>
          <label class="field field--wide">
            <span>Bemerkung</span>
            <Textarea v-model="form.notes" rows="3" auto-resize />
          </label>
        </div>
      </details>

      <!-- Zusatzdaten der Gruppe: Fahrzeugdaten bzw. Angaben zum Medizinprodukt -->
      <template v-if="mode === 'edit' && vehicleSections.length">
        <details v-for="section in vehicleSections" :key="section.name" class="block more" :open="section.name === 'Einsatz' || section.name === 'Medizinprodukt'">
          <summary>{{ section.name }}</summary>
          <div class="grid">
            <label v-for="spec in section.fields" :key="spec.key" class="field">
              <span>{{ spec.label }}</span>
              <InputText
                v-model="vehicleData[spec.key]"
                :type="spec.kind === 'date' ? 'date' : 'text'"
                :inputmode="spec.kind === 'int' ? 'numeric' : spec.kind === 'decimal' ? 'decimal' : undefined"
                :maxlength="spec.max_length ?? undefined"
              />
            </label>
            <label v-if="isVehicle && section.name === 'Einsatz'" class="field">
              <span>Tank-PIN</span>
              <span class="pin">
                <InputText v-model="fuelPin" :type="showPin ? 'text' : 'password'" maxlength="10" autocomplete="off" inputmode="numeric" :placeholder="source?.has_fuel_pin && !pinLoaded ? '••••' : ''" @focus="loadPin" />
                <Button :icon="showPin ? 'pi pi-eye-slash' : 'pi pi-eye'" text rounded severity="secondary" :aria-label="showPin ? 'PIN verbergen' : 'PIN anzeigen'" @click="togglePin" />
              </span>
            </label>
          </div>
        </details>
      </template>
      <!-- Vorschläge aus den Auswahllisten der Gerätegruppe (MPF-Vorgabelisten) -->
      <datalist v-for="(column, field) in LIST_COLUMN" :id="`${formId}-${field}`" :key="field">
        <option v-for="value in optionsFor(field, column)" :key="value" :value="value"></option>
      </datalist>
    </form>

    <template #footer>
      <span v-if="syncNote" class="footer-note">{{ syncNote }}</span>
      <Button label="Abbrechen" text severity="secondary" @click="emit('update:visible', false)" />
      <Button v-if="mode !== 'edit'" label="Speichern & nächstes" icon="pi pi-plus" severity="secondary" outlined :loading="busy === 'next'" :disabled="!!busy" @click="save(true)" />
      <Button
        type="submit"
        :form="formId"
        :label="mode === 'edit' ? 'Speichern' : 'Anlegen'"
        icon="pi pi-check"
        :loading="busy === 'save'"
        :disabled="!!busy || (mode === 'edit' && !dirty)"
      />
    </template>
  </AppDialog>
</template>

<script setup lang="ts">
import { computed, nextTick, onMounted, reactive, ref, watch, type ComponentPublicInstance } from 'vue'
import { catalogsApi } from '@/api/catalogs'
import Button from 'primevue/button'
import AppDialog from '@/components/common/AppDialog.vue'
import InputNumber from 'primevue/inputnumber'
import InputText from 'primevue/inputtext'
import Select from 'primevue/select'
import Textarea from 'primevue/textarea'
import { useToast } from 'primevue/usetoast'
import { isAxiosError } from 'axios'
import { contactsApi } from '@/api/contacts'
import { moduleEnabled } from '@/composables/useClientConfiguration'
import { equipmentApi } from '@/api/equipment'
import { useAuthStore } from '@/stores/auth'
import { useDepartmentsStore } from '@/stores/departments'
import type { ContactListRow } from '@/types/contacts'
import type { Article, AssetDetail, EquipmentGroup, VehicleFieldSpec } from '@/types/equipment'
import { getApiErrorMessage } from '@/utils/apiError'
import {
  MPF_LIMITS,
  UNIQUE_FIELDS,
  changedFields,
  copyForm,
  emptyForm,
  formFromAsset,
  limitHint,
  nextNumber,
  type AssetForm,
} from '@/utils/assetForm'

type Mode = 'edit' | 'copy' | 'new'
const props = defineProps<{ visible: boolean; mode: Mode; asset?: AssetDetail | null; presetBarcode?: string; article?: Article | null }>()
const emit = defineEmits<{ 'update:visible': [value: boolean]; saved: [asset: AssetDetail] }>()
const toast = useToast()
const departmentsStore = useDepartmentsStore()

const formId = `asset-edit-${Math.random().toString(36).slice(2, 8)}`
// Beim Öffnen festhalten: nach jedem „Speichern & nächstes“ zeigt die Seite schon das neue Stück.
const source = props.asset ?? null
const template = computed(() => source)
const original = props.mode === 'edit' && source ? formFromAsset(source) : emptyForm()
const form = reactive<AssetForm>(
  props.mode === 'edit' && source ? formFromAsset(source) : props.mode === 'copy' && source ? copyForm(source) : emptyForm()
)
if (props.presetBarcode) form.barcode = props.presetBarcode
// Neues Stück zu einem Artikel: Basisdaten kommen aus dem Artikel (der Server übernimmt sie verbindlich).
if (props.mode === 'new' && props.article) {
  form.name = props.article.name
  form.model = props.article.model
  form.manufacturer = props.article.manufacturer
  form.category = props.article.category
  if (props.article.max_washes != null) form.max_washes = props.article.max_washes
}
const errors = reactive<Record<string, string>>({})
const busy = ref<'' | 'save' | 'next'>('')
const createdNames = ref<string[]>([])
const groups = ref<EquipmentGroup[]>([])
const vehicles = ref<{ id: number; label: string }[]>([])
const groupCode = ref<string | null>(props.article?.group ?? null)
const departments = computed(() => departmentsStore.departments)
const departmentId = ref<number | null>(departmentsStore.activeDepartmentId ?? departmentsStore.departments[0]?.id ?? null)
const nameInput = ref<ComponentPublicInstance | null>(null)
const idRefs: Record<string, HTMLInputElement | null> = {}

const groupKind = computed(() => (props.mode === 'new' ? groups.value.find((g) => g.code === groupCode.value)?.kind : source?.group.kind))
const isVehicle = computed(() => groupKind.value === 'vehicle')
const isPsa = computed(() => groupKind.value === 'psa')
const dirty = computed(() => Object.keys(changedFields(original, form)).length > 0 || vehicleDirty.value || pinDirty.value || contactsDirty.value)

// --- Adressbuch: Hersteller und Lieferant --------------------------------------------------------
const auth = useAuthStore()
const contacts = ref<ContactListRow[]>([])
const contactOptions = computed(() => contacts.value.map((c) => ({ id: c.id, label: [c.display_name, c.city].filter(Boolean).join(' · '), name: c.display_name })))
const supplierOptions = computed(() => contactOptions.value.filter((o) => contacts.value.find((c) => c.id === o.id)?.is_supplier))
const manufacturerContact = ref<number | null>(source?.manufacturer_contact?.id ?? null)
const supplierContact = ref<number | null>(source?.supplier_contact?.id ?? null)
const contactsDirty = computed(
  () => manufacturerContact.value !== (source?.manufacturer_contact?.id ?? null) || supplierContact.value !== (source?.supplier_contact?.id ?? null)
)
function onMakerPicked() {
  const picked = contactOptions.value.find((o) => o.id === manufacturerContact.value)
  if (picked) form.manufacturer = picked.name.slice(0, MPF_LIMITS.manufacturer ?? 100) // Herstellertext wie in MPF mitführen
}
async function loadContacts() {
  if (props.mode !== 'edit' || !moduleEnabled('contacts') || !auth.hasPerm('contacts.view_contact')) return
  try {
    contacts.value = (await contactsApi.list()).data
  } catch {
    contacts.value = [] // Auswahl ist eine Hilfe, kein Muss
  }
}
const moreOpen = computed(() => props.mode === 'edit' && Boolean(form.notes || form.built_year || form.purchase_date || form.retire_by))
const header = computed(() =>
  props.mode === 'edit'
    ? `${source?.name ?? 'Stück'} bearbeiten`
    : props.mode === 'copy'
      ? 'Ähnliches Stück anlegen'
      : props.article
        ? `Neues Stück: ${[props.article.name, props.article.model].filter(Boolean).join(' ')}`
        : 'Neues Stück'
)
const syncNote = computed(() => (props.mode === 'edit' ? '' : 'Wird auch in MPF angelegt, sobald der Abgleich läuft.'))

type TextKey = Extract<keyof AssetForm, 'model' | 'manufacturer' | 'category' | 'size' | 'plate' | 'number' | 'barcode' | 'barcode2' | 'inventory_number' | 'serial_number'>
// Nur Felder, die es in MPF für die Gruppe gibt (sonst bliebe die Eingabe einseitig):
// Größe/Wäschen nur Kleidung, Kennzeichen nur Fahrzeuge, Fahrzeuge ohne Hersteller/Seriennummer.
const describeFields = computed<{ key: TextKey; label: string }[]>(() => [
  { key: 'model', label: 'Typ / Modell' },
  ...(isVehicle.value ? [] : [{ key: 'manufacturer' as const, label: 'Hersteller' }]),
  { key: 'category', label: 'Kategorie' },
  ...(isVehicle.value ? [{ key: 'plate' as const, label: 'Kennzeichen' }] : []),
  ...(isPsa.value ? [{ key: 'size' as const, label: 'Größe' }] : []),
])
const idFields = computed<{ key: TextKey; label: string }[]>(() => [
  { key: 'number', label: 'Nummer' },
  { key: 'barcode', label: 'Barcode' },
  { key: 'inventory_number', label: 'Inventarnummer' },
  ...(isVehicle.value ? [] : [{ key: 'serial_number' as const, label: 'Seriennummer' }]),
  { key: 'barcode2', label: 'Barcode 2' },
])

function setIdRef(key: string, el: Element | ComponentPublicInstance | null) {
  idRefs[key] = el ? ((('$el' in el ? el.$el : el) as HTMLInputElement) ?? null) : null
}

function focusFirst() {
  void nextTick(() => {
    const target = props.mode === 'copy' ? idRefs.number : ((nameInput.value?.$el as HTMLInputElement | undefined) ?? null)
    target?.focus()
  })
}

function validate() {
  for (const key of Object.keys(errors)) delete errors[key]
  if (!form.name.trim()) errors.name = 'Bitte eine Bezeichnung angeben.'
  if (props.mode === 'new' && !groupCode.value) errors.group = 'Bitte eine Gerätegruppe wählen.'
  return Object.keys(errors).length === 0
}

function payload() {
  const data = changedFields(props.mode === 'edit' ? original : emptyForm(), form)
  if (props.mode === 'copy') {
    // Vorlage liefert den Rest; gesendet wird nur, was vom Vorschlag abweicht (auch bewusst Geleertes)
    return { ...changedFields(copyForm(source!), form), copy_from: source!.id }
  }
  if (props.mode === 'new') return { ...data, group: groupCode.value ?? undefined, department: departmentId.value, ...(props.article ? { article: props.article.id } : {}) }
  const extra: { details?: Record<string, string>; fuel_pin?: string; manufacturer_contact?: number | null; supplier_contact?: number | null } = {}
  if (vehicleDirty.value) extra.details = { ...vehicleData }
  if (pinDirty.value) extra.fuel_pin = fuelPin.value.trim()
  if (manufacturerContact.value !== (source?.manufacturer_contact?.id ?? null)) extra.manufacturer_contact = manufacturerContact.value
  if (supplierContact.value !== (source?.supplier_contact?.id ?? null)) extra.supplier_contact = supplierContact.value
  return { ...data, ...extra }
}

// --- Fahrzeugdaten (FZG_STAMM) und Tank-PIN -------------------------------------------------------
const vehicleData = reactive<Record<string, string>>(
  Object.fromEntries(Object.entries(source?.details ?? {}).map(([k, v]) => [k, String(v)]))
)
const vehicleOriginal = JSON.stringify(vehicleData)
const vehicleDirty = computed(() => JSON.stringify(vehicleData) !== vehicleOriginal)
const vehicleSections = computed(() => {
  const sections = new Map<string, VehicleFieldSpec[]>()
  for (const spec of source?.vehicle_fields ?? []) sections.set(spec.section, [...(sections.get(spec.section) ?? []), spec])
  return [...sections.entries()].map(([name, fields]) => ({ name, fields }))
})
const fuelPin = ref('')
const pinOriginal = ref('')
const pinLoaded = ref(false)
const showPin = ref(false)
const pinDirty = computed(() => pinLoaded.value && fuelPin.value.trim() !== pinOriginal.value)
async function loadPin() {
  if (pinLoaded.value || !source?.has_fuel_pin) {
    pinLoaded.value = true
    return
  }
  try {
    const pin = (await equipmentApi.fuelPin(source.id)).data.fuel_pin
    fuelPin.value = pin
    pinOriginal.value = pin
  } finally {
    pinLoaded.value = true
  }
}
async function togglePin() {
  await loadPin()
  showPin.value = !showPin.value
}

async function save(another: boolean) {
  if (!validate()) return
  busy.value = another ? 'next' : 'save'
  try {
    const response = props.mode === 'edit' ? await equipmentApi.update(source!.id, payload()) : await equipmentApi.create(payload())
    emit('saved', response.data)
    if (another) {
      createdNames.value.push([response.data.name, response.data.number].filter(Boolean).join(' '))
      const previous = form.number
      for (const key of UNIQUE_FIELDS) form[key] = ''
      form.number = nextNumber(previous)
      void nextTick(() => (form.number ? idRefs.barcode : idRefs.number)?.focus())
    } else {
      toast.add({ severity: 'success', summary: props.mode === 'edit' ? 'Gespeichert' : 'Angelegt', life: 2500 })
      emit('update:visible', false)
    }
  } catch (error) {
    const data = isAxiosError(error) ? error.response?.data : null
    if (data && typeof data === 'object' && !Array.isArray(data)) {
      for (const [key, value] of Object.entries(data as Record<string, unknown>)) errors[key] = Array.isArray(value) ? String(value[0]) : String(value)
    }
    toast.add({ severity: 'error', summary: 'Nicht gespeichert', detail: getApiErrorMessage(error, 'Bitte Eingaben prüfen.'), life: 8000 })
  } finally {
    busy.value = ''
  }
}

// Feld → Auswahlliste (Spalte in MPF); die Liste heißt <Gruppe>_<Spalte>, z. B. GSO_TYP
const LIST_COLUMN: Partial<Record<keyof AssetForm, string>> = { name: 'BEZEICHNUNG', model: 'TYP', category: 'GRUPPE', location: 'STANDORT' }
const suggestions = ref<Record<string, string[]>>({})
/** Lagerplätze zuerst, danach die Standort-Vorschläge der Gerätegruppe aus MPF. */
const roomNames = ref<string[]>([])
function optionsFor(field: string, column: string | undefined) {
  const listed = suggestions.value[`${groupForLists.value}_${column}`] ?? []
  return field === 'location' ? [...new Set([...roomNames.value, ...listed])] : listed
}
equipmentApi.rooms().then(({ data }) => (roomNames.value = data.rooms.map((r) => r.name))).catch(() => {})
const groupForLists = computed(() => (props.mode === 'new' ? groupCode.value : source?.group.code) ?? '')
watch(
  groupForLists,
  async (code) => {
    if (!code) return
    try {
      suggestions.value = (await catalogsApi.suggestions(Object.values(LIST_COLUMN).map((c) => `${code}_${c}`))).data
    } catch {
      suggestions.value = {} // Vorschläge sind eine Hilfe, kein Muss
    }
  },
  { immediate: true }
)

onMounted(async () => {
  focusFirst()
  void loadContacts()
  const [groupResponse, vehicleResponse] = await Promise.all([
    props.mode === 'new' ? equipmentApi.groups() : Promise.resolve(null),
    equipmentApi.assets({ kind: 'vehicle', limit: 200 }),
  ])
  if (groupResponse) groups.value = groupResponse.data
  vehicles.value = vehicleResponse.data.results
    .filter((v) => v.id !== source?.id)
    .map((v) => ({ id: v.id, label: [v.name, v.plate].filter(Boolean).join(' · ') }))
})
</script>

<style scoped>
.edit { display: grid; gap: var(--jf-space-2); }
.lead { margin: 0; color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); }
.created { margin: 0; display: flex; gap: var(--jf-space-1); align-items: baseline; padding: var(--jf-space-1) var(--jf-space-1-5); border-radius: var(--jf-radius-md); background: var(--jf-color-success-surface); color: var(--jf-color-success); font-size: var(--jf-text-sm); }
.block { margin: 0; padding: 0; border: 0; display: grid; gap: var(--jf-space-1); min-width: 0; }
.block legend, .more summary { padding: 0; margin-bottom: var(--jf-space-1); font-size: var(--jf-text-xs); font-weight: var(--jf-weight-bold); letter-spacing: 0.06em; text-transform: uppercase; color: var(--jf-color-text-muted); }
.more summary { cursor: pointer; }
.grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(min(13rem, 100%), 1fr)); gap: var(--jf-space-1-5); }
.field { display: grid; gap: 4px; align-content: start; font-size: var(--jf-text-sm); font-weight: var(--jf-weight-semibold); min-width: 0; }
.field--wide { grid-column: 1 / -1; }
.field em { color: var(--jf-color-danger); font-style: normal; }
.field :deep(input), .field :deep(.p-select), .field :deep(textarea), .field :deep(.p-inputnumber) { width: 100%; }
.hint { font-weight: var(--jf-weight-regular, 400); font-size: var(--jf-text-xs); color: var(--jf-color-text-muted); }
.hint--warn { margin: 0; display: flex; gap: var(--jf-space-1); align-items: baseline; color: var(--jf-color-warning, var(--jf-color-text-muted)); }
.error { font-weight: var(--jf-weight-regular, 400); font-size: var(--jf-text-xs); color: var(--jf-color-danger); }
.pin { display: flex; align-items: center; gap: 4px; }
.pin :deep(input) { flex: 1; }
.footer-note { margin-right: auto; align-self: center; font-size: var(--jf-text-xs); color: var(--jf-color-text-muted); }
</style>

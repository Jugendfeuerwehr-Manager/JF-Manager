<template>
  <AppDialog :visible="visible" :header="`Prüfung erfassen · ${asset.name} ${asset.number}`" :style="{ width: 'min(36rem, 96vw)' }" @update:visible="emit('update:visible', $event)">
    <StateView v-if="state" :kind="state" @retry="load" />
    <form v-else class="inspect" @submit.prevent="submit">
      <label class="field">
        <span>Prüfart</span>
        <Select v-model="typeId" :options="types" option-value="id" :option-label="typeLabel" placeholder="Prüfart wählen" />
      </label>
      <p v-if="selected?.due_date" class="muted">
        Fällig am {{ formatDay(selected.due_date) }}<template v-if="selected.interval"> · Intervall {{ selected.interval }}</template>
      </p>

      <fieldset v-if="selected?.checklist.length" class="checklist">
        <legend>Prüfpunkte</legend>
        <div v-for="point in selected.checklist" :key="point.position" class="point" :class="{ 'point--bad': status(point) === false }">
          <label :for="`p-${point.position}`" class="point__label">
            {{ point.label }}
            <span v-if="point.kind === 'numeric' && (point.min || point.max)" class="muted">Soll {{ range(point) }}</span>
          </label>
          <div v-if="point.kind === 'boolean'" class="yesno" role="group" :aria-label="point.label">
            <button type="button" :aria-pressed="values[point.position] === true" @click="values[point.position] = true">Ja</button>
            <button type="button" :aria-pressed="values[point.position] === false" @click="values[point.position] = false">Nein</button>
          </div>
          <span v-else class="value">
            <InputText
              :id="`p-${point.position}`"
              v-model="(values[point.position] as string)"
              :inputmode="point.kind === 'numeric' ? 'decimal' : 'text'"
              autocomplete="off"
              :invalid="status(point) === false"
            />
            <span v-if="point.unit" class="muted">{{ point.unit }}</span>
          </span>
          <i v-if="status(point) === true" class="pi pi-check-circle ok" aria-label="in Ordnung"></i>
          <i v-else-if="status(point) === false" class="pi pi-exclamation-triangle bad" aria-label="außerhalb des Sollbereichs"></i>
        </div>
      </fieldset>

      <Message v-if="outOfRange && result === 'passed'" severity="warn" :closable="false">
        {{ outOfRange }} Prüfpunkt{{ outOfRange === 1 ? ' ist' : 'e sind' }} nicht in Ordnung. „Bestanden“ ist so nicht möglich.
        <Button label="Als nicht bestanden erfassen" text size="small" @click="result = 'failed'" />
      </Message>

      <div class="field">
        <span>Ergebnis</span>
        <SegmentedControl v-model="result" :options="resultOptions" label="Ergebnis" />
      </div>
      <label v-if="result === 'failed'" class="check">
        <Checkbox v-model="markDefect" binary input-id="mark-defect" />
        <span>Stück als defekt markieren (nicht mehr ausgeben)</span>
      </label>
      <div class="row">
        <label class="field"><span>Datum</span><InputText v-model="date" type="date" required /></label>
        <label class="field"><span>Prüfstelle</span><InputText v-model="place" placeholder="z. B. Atemschutzwerkstatt" /></label>
      </div>
      <label class="field"><span>Bemerkung</span><Textarea v-model="notes" rows="2" auto-resize /></label>
      <p class="muted small">Ein offener Prüftermin wird damit erledigt; der nächste Termin ergibt sich aus dem Intervall und wird auch in MPF eingetragen.</p>
      <p v-if="result === 'passed' && !outOfRange && missing" :id="missingId" class="muted" aria-live="polite">
        Für „Bestanden“ {{ missing === 1 ? 'fehlt noch 1 Prüfpunkt' : `fehlen noch ${missing} Prüfpunkte` }}.
      </p>
      <div class="buttons">
        <Button label="Abbrechen" text severity="secondary" type="button" @click="emit('update:visible', false)" />
        <Button :label="result === 'passed' ? 'Bestanden speichern' : 'Mängel speichern'" :severity="result === 'passed' ? undefined : 'danger'" type="submit" :disabled="!selected || blocked" :aria-describedby="blocked ? missingId : undefined" :loading="busy" />
      </div>
    </form>
  </AppDialog>
</template>

<script setup lang="ts">
import { computed, reactive, ref, useId, watch } from 'vue'
import Button from 'primevue/button'
import Checkbox from 'primevue/checkbox'
import AppDialog from '@/components/common/AppDialog.vue'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import Select from 'primevue/select'
import Textarea from 'primevue/textarea'
import { useToast } from 'primevue/usetoast'
import SegmentedControl, { type SegmentedOption } from '@/components/common/SegmentedControl.vue'
import StateView, { stateForError, type StateKind } from '@/components/common/StateView.vue'
import { equipmentApi } from '@/api/equipment'
import type { AssetDetail, ChecklistPoint, Inspection, InspectionTypeOption } from '@/types/equipment'
import { classifyApiError, getApiErrorMessage } from '@/utils/apiError'
import { formatDay } from '@/utils/equipmentDue'
import { checkPoint, requiredPoints } from '@/utils/inspectionChecks'

const props = defineProps<{ visible: boolean; asset: AssetDetail; presetCode?: string }>()
const emit = defineEmits<{ 'update:visible': [value: boolean]; recorded: [asset: AssetDetail & { recorded: Inspection }] }>()
const toast = useToast()

const types = ref<InspectionTypeOption[]>([])
const typeId = ref<number | null>(null)
const state = ref<StateKind | null>('loading')
const result = ref<'passed' | 'failed'>('passed')
const markDefect = ref(true)
const date = ref(new Date().toISOString().slice(0, 10))
const place = ref('')
const notes = ref('')
const values = reactive<Record<number, string | boolean>>({})
const busy = ref(false)

const resultOptions: SegmentedOption<'passed' | 'failed'>[] = [
  { value: 'passed', label: 'Bestanden' },
  { value: 'failed', label: 'Nicht bestanden' },
]
const selected = computed(() => types.value.find((t) => t.id === typeId.value) ?? null)
const typeLabel = (t: InspectionTypeOption) => (t.due_date ? `${t.name} · fällig ${formatDay(t.due_date)}` : t.name)
const range = (p: ChecklistPoint) => [p.min ?? '…', p.max ?? '…'].join(' – ').replace(/\./g, ',')
const status = (p: ChecklistPoint) => checkPoint(p, values[p.position])
const outOfRange = computed(() => selected.value?.checklist.filter((p) => status(p) === false).length ?? 0)
const missing = computed(() => requiredPoints(selected.value?.checklist ?? []).filter((p) => status(p) === null).length)
const blocked = computed(() => result.value === 'passed' && (outOfRange.value > 0 || missing.value > 0))
const missingId = useId()

async function load() {
  state.value = 'loading'
  try {
    types.value = (await equipmentApi.inspectionTypes(props.asset.id)).data
    const preset = props.presetCode ? types.value.find((t) => t.code.toUpperCase() === props.presetCode!.toUpperCase()) : undefined
    typeId.value = (preset ?? types.value[0])?.id ?? null
    state.value = types.value.length ? null : 'empty'
  } catch (error) {
    state.value = stateForError(classifyApiError(error))
  }
}

watch(
  () => props.visible,
  (open) => {
    if (!open) return
    result.value = 'passed'
    notes.value = ''
    Object.keys(values).forEach((k) => delete values[Number(k)])
    void load()
  },
  { immediate: true }
)
watch(typeId, () => Object.keys(values).forEach((k) => delete values[Number(k)]))

async function submit() {
  if (!selected.value || blocked.value) return
  busy.value = true
  try {
    const payload = {
      type: selected.value.id,
      date: date.value,
      result: result.value,
      place: place.value,
      notes: notes.value,
      values: Object.fromEntries(Object.entries(values).filter(([, v]) => v !== '')),
      mark_defect: result.value === 'failed' && markDefect.value,
    }
    const response = await equipmentApi.inspect(props.asset.id, payload)
    emit('recorded', response.data)
    emit('update:visible', false)
    toast.add({ severity: result.value === 'passed' ? 'success' : 'warn', summary: result.value === 'passed' ? 'Prüfung gespeichert' : 'Mängel gespeichert', life: 3000 })
  } catch (error) {
    toast.add({ severity: 'error', summary: 'Nicht gespeichert', detail: getApiErrorMessage(error, 'Bitte erneut versuchen.'), life: 8000 })
  } finally {
    busy.value = false
  }
}
</script>

<style scoped>
.inspect { display: grid; grid-template-columns: minmax(0, 1fr); gap: var(--jf-space-2); }
.field { display: grid; grid-template-columns: minmax(0, 1fr); gap: var(--jf-space-0-5); font-size: var(--jf-text-sm); font-weight: var(--jf-weight-semibold); min-width: 0; }
.field :deep(input), .field :deep(.p-select), .field :deep(textarea) { width: 100%; }
.row { display: grid; grid-template-columns: repeat(auto-fit, minmax(12rem, 1fr)); gap: var(--jf-space-1-5); }
.muted { margin: 0; color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); font-weight: normal; }
.small { font-size: var(--jf-text-xs); }
.checklist { border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-md); padding: var(--jf-space-1) var(--jf-space-1-5); display: grid; gap: var(--jf-space-1); margin: 0; }
.checklist legend { font-size: var(--jf-text-sm); font-weight: var(--jf-weight-semibold); padding: 0 4px; }
.point { display: grid; grid-template-columns: minmax(0, 1fr) auto 1.25rem; align-items: center; gap: var(--jf-space-1); padding: 4px 0; border-bottom: 1px solid var(--jf-color-border); }
.point:last-child { border-bottom: 0; }
.point__label { display: grid; font-size: var(--jf-text-sm); }
.value { display: inline-flex; align-items: center; gap: 6px; }
.value :deep(input) { width: 6.5rem; min-height: 2.75rem; text-align: right; font-size: var(--jf-text-md); }
.yesno { display: inline-flex; border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-md); overflow: hidden; }
.yesno button { min-width: 3.25rem; min-height: 2.75rem; border: 0; background: transparent; color: var(--jf-color-text); font: inherit; cursor: pointer; }
.yesno button[aria-pressed='true'] { background: var(--jf-color-selected); color: var(--jf-color-selected-text); font-weight: var(--jf-weight-semibold); }
.yesno button:focus-visible { outline: var(--jf-focus-ring); outline-offset: -2px; }
.ok { color: var(--jf-color-success); }
.bad { color: var(--jf-color-danger); }
.check { display: flex; align-items: center; gap: var(--jf-space-1); font-size: var(--jf-text-sm); }
.buttons { display: flex; justify-content: flex-end; gap: var(--jf-space-1); flex-wrap: wrap; }
</style>

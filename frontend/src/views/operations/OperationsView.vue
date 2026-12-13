<template>
  <div class="ops-page">
  <OperationsAreaHeader active="operations">
    <template v-if="mayAdd" #actions><Button label="Einsatz anlegen" icon="pi pi-bolt" @click="quickOpen = true" /></template>
  </OperationsAreaHeader>
  <button v-for="op in running" :key="op.id" type="button" class="running" @click="open(op.id)">
    <span class="running__dot" aria-hidden="true"></span>
    <span class="running__text"><strong>{{ op.keyword || op.kind || 'Einsatz' }} läuft</strong> · seit {{ formatTime(op.alarm_at) }} · {{ [op.street, op.city].filter(Boolean).join(', ') || 'ohne Ort' }} · {{ op.people_count }} Kräfte</span>
    <span class="running__open">Öffnen<i class="pi pi-arrow-right" aria-hidden="true"></i></span>
  </button>
  <div class="ops" :class="{ 'ops--open': Boolean(current) }">
    <section class="card list-card" aria-label="Einsatzliste">
      <StateView v-if="state" :kind="state" @retry="load" />
      <template v-else>
        <p v-if="!rows.length" class="muted">Noch keine Einsätze.</p>
        <ul v-else class="rows">
          <li v-for="row in rows" :key="row.id">
            <button type="button" class="row" :class="{ 'is-open': current?.id === row.id }" @click="open(row.id)">
              <span class="row__name">{{ row.keyword || row.kind || 'Einsatz' }}<span v-if="row.status === 'open'" class="badge badge--open">läuft</span></span>
              <span class="muted">{{ formatTime(row.alarm_at) }} · {{ [row.street, row.city].filter(Boolean).join(', ') || 'ohne Ort' }} · {{ row.people_count }} Kräfte</span>
            </button>
          </li>
        </ul>
      </template>
    </section>

    <section v-if="current" class="card detail" aria-labelledby="op-title">
      <div class="detail__head">
        <Button icon="pi pi-arrow-left" text rounded severity="secondary" class="detail__back" aria-label="Zurück zur Liste" @click="current = null" />
        <div class="detail__title">
          <h2 id="op-title">{{ current.keyword || current.kind || 'Einsatz' }} <span v-if="current.number" class="muted">Nr. {{ current.number }}</span></h2>
          <p class="muted">Alarm {{ formatTime(current.alarm_at) }}<template v-if="current.ended_at"> · Ende {{ formatTime(current.ended_at) }}</template></p>
        </div>
        <span class="badge" :class="locked ? 'badge--done' : 'badge--open'">{{ locked ? 'abgeschlossen' : 'läuft' }}</span>
      </div>
      <p v-if="locked" class="hint"><i class="pi pi-lock" aria-hidden="true"></i> Abgeschlossen am {{ formatTime(current.finalized_at) }}. Änderungen nur mit Begründung (werden protokolliert).</p>

      <form class="block" @submit.prevent="saveBasics">
        <h3>Einsatzdaten</h3>
        <div class="grid">
          <label class="field"><span>Alarmstichwort</span><InputText v-model="basics.keyword" maxlength="30" :disabled="!editable" /></label>
          <label class="field"><span>Einsatzart</span><InputText v-model="basics.kind" maxlength="30" :disabled="!editable" /></label>
          <label class="field"><span>Einsatznummer</span><InputText v-model="basics.number" maxlength="15" :disabled="!editable" /></label>
          <label class="field"><span>Einsatzleitung</span><InputText v-model="basics.leader" maxlength="30" :disabled="!editable" /></label>
          <label class="field"><span>Alarm</span><InputText v-model="basics.alarm_at" type="datetime-local" :disabled="!editable" /></label>
          <label class="field"><span>Ende</span><InputText v-model="basics.ended_at" type="datetime-local" :disabled="!editable" /></label>
          <label class="field"><span>Objekt</span><InputText v-model="basics.place_object" maxlength="60" :disabled="!editable" /></label>
          <label class="field"><span>Straße</span><InputText v-model="basics.street" maxlength="60" :disabled="!editable" /></label>
          <label class="field"><span>Ort</span><InputText v-model="basics.city" maxlength="60" :disabled="!editable" /></label>
          <label class="field"><span>Lage</span><InputText v-model="basics.situation" maxlength="30" :disabled="!editable" /></label>
          <label class="field"><span>Ursache</span><InputText v-model="basics.cause" maxlength="30" :disabled="!editable" /></label>
          <label class="field"><span>Gerettete Personen</span><InputNumber v-model="basics.rescued_people" :min="0" :disabled="!editable" input-id="op-rescued" /></label>
          <label class="field field--wide"><span>Bericht</span><Textarea v-model="basics.report" rows="4" auto-resize :disabled="!editable" /></label>
        </div>
        <div v-if="editable" class="actions">
          <InputText v-if="locked" v-model="reason" placeholder="Begründung der Änderung" aria-label="Begründung der Änderung" class="reason" />
          <Button type="submit" label="Speichern" icon="pi pi-check" size="small" :loading="busy" />
        </div>
      </form>

      <section class="block" aria-labelledby="veh-title">
        <h3 id="veh-title">Fahrzeuge ({{ current.vehicles.length }})</h3>
        <ul class="lines">
          <li v-for="v in current.vehicles" :key="v.id">
            <span>{{ v.vehicle_ref.name }} <span class="muted">{{ v.vehicle_ref.plate }}</span></span>
            <Button v-if="editable" icon="pi pi-times" text rounded size="small" severity="secondary" :aria-label="`${v.vehicle_ref.name} entfernen`" @click="removeLine('vehicles', v.id)" />
          </li>
        </ul>
        <div v-if="editable && equipmentOn" class="add">
          <Select v-model="pickVehicle" :options="vehicleOptions" option-label="label" option-value="id" placeholder="Fahrzeug hinzufügen" filter class="grow" />
          <Button label="Hinzufügen" size="small" outlined :disabled="!pickVehicle" @click="addLine('vehicles', { vehicle: pickVehicle }); pickVehicle = null" />
        </div>
      </section>

      <section class="block" aria-labelledby="crew-title">
        <h3 id="crew-title">Einsatzkräfte ({{ current.people.length }})<template v-if="respiratoryOpen"> · {{ respiratoryOpen }} Atemschutz unbestätigt</template></h3>
        <ul class="lines">
          <li v-for="p in current.people" :key="p.id" class="person">
            <span class="person__main">
              <strong>{{ p.member_name }}</strong>
              <span class="muted">{{ [p.vehicle_ref?.name, p.task, p.self_checked_in ? 'selbst eingebucht' : ''].filter(Boolean).join(' · ') }}</span>
              <span v-if="p.respiratory" class="as" :class="{ 'as--ok': p.confirmed_at }">
                <i class="pi pi-shield" aria-hidden="true"></i>
                Atemschutz<template v-if="p.apparatus_ref"> · PA {{ p.apparatus_ref.number || p.apparatus_ref.name }}</template><template v-if="p.mask_ref"> · Maske {{ p.mask_ref.number || p.mask_ref.name }}</template><template v-if="p.respiratory_minutes"> · {{ p.respiratory_minutes }} min</template>
                · {{ p.confirmed_at ? 'bestätigt' : 'unbestätigt' }}
              </span>
            </span>
            <Button v-if="p.respiratory && !p.confirmed_at && current.may.finalize" label="Bestätigen" size="small" text @click="confirm([p.id])" />
            <Button v-if="editable" icon="pi pi-times" text rounded size="small" severity="secondary" :aria-label="`${p.member_name} entfernen`" @click="removeLine('people', p.id)" />
          </li>
        </ul>
        <div v-if="editable" class="add">
          <Select v-model="pickMember" :options="memberOptions" option-label="label" option-value="id" placeholder="Mitglied hinzufügen" filter class="grow" />
          <label class="check"><Checkbox v-model="pickRespiratory" binary input-id="pick-as" /> Atemschutz</label>
          <Button label="Hinzufügen" size="small" outlined :disabled="!pickMember" @click="addPerson" />
        </div>
      </section>

      <section v-if="equipmentOn || current.equipment.length" class="block" aria-labelledby="eq-title">
        <h3 id="eq-title">Eingesetzte Geräte ({{ current.equipment.length }})</h3>
        <p class="muted">Werden beim Abschluss als „nach Einsatz prüfen“ in die Fälligkeiten des Gerätewarts gestellt – ebenso alle benutzten Pressluftatmer und Masken.</p>
        <ul class="lines">
          <li v-for="e in current.equipment" :key="e.id">
            <span>{{ e.asset_ref.name }} <span class="muted">{{ e.asset_ref.number }}</span></span>
            <Button v-if="editable" icon="pi pi-times" text rounded size="small" severity="secondary" :aria-label="`${e.asset_ref.name} entfernen`" @click="removeLine('equipment', e.id)" />
          </li>
        </ul>
        <form v-if="editable && equipmentOn" class="add" @submit.prevent="addByCode">
          <InputText v-model="code" placeholder="Barcode / Inventarnummer scannen" aria-label="Gerät per Barcode hinzufügen" class="grow" />
          <Button type="submit" label="Hinzufügen" size="small" outlined :disabled="!code.trim()" />
        </form>
      </section>

      <section class="block" aria-labelledby="diary-title">
        <h3 id="diary-title">Einsatztagebuch</h3>
        <ol class="diary">
          <li v-for="d in current.diary" :key="d.id"><span class="muted">{{ formatTime(d.at) }}<template v-if="d.sender"> · {{ d.sender }}</template></span> {{ d.message }}</li>
        </ol>
        <form v-if="editable" class="add" @submit.prevent="addDiary">
          <InputText v-model="diaryText" placeholder="Meldung" aria-label="Meldung ins Einsatztagebuch" class="grow" />
          <Button type="submit" label="Eintragen" size="small" outlined :disabled="!diaryText.trim()" />
        </form>
      </section>

      <section v-if="current.changes.length" class="block">
        <h3>Änderungen nach Abschluss</h3>
        <ul class="lines"><li v-for="c in current.changes" :key="c.at">{{ formatTime(c.at) }} – {{ c.reason }} <span class="muted">({{ c.fields.join(', ') }})</span></li></ul>
      </section>

      <div v-if="!locked && current.may.finalize" class="actions">
        <Button label="Einsatz abschließen" icon="pi pi-lock" severity="success" :loading="busy" @click="finalize" />
      </div>
    </section>

    <Dialog v-model:visible="quickOpen" modal header="Einsatz anlegen" :style="{ width: 'min(28rem, 96vw)' }">
      <form class="quick" @submit.prevent="quickCreate">
        <label class="field"><span>Alarmstichwort</span><InputText v-model="quick.keyword" maxlength="30" autofocus placeholder="z. B. B2 Zimmerbrand" /></label>
        <label class="field"><span>Straße</span><InputText v-model="quick.street" maxlength="60" /></label>
        <label class="field"><span>Ort</span><InputText v-model="quick.city" maxlength="60" /></label>
        <label v-if="departments.length > 1" class="field"><span>Abteilung</span><Select v-model="quick.department" :options="departments" option-label="name" option-value="id" /></label>
        <p class="muted">Alarmzeit = jetzt. Alles Weitere später.</p>
        <Button type="submit" label="Anlegen" icon="pi pi-bolt" :loading="busy" />
      </form>
    </Dialog>
  </div>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import Button from 'primevue/button'
import Checkbox from 'primevue/checkbox'
import Dialog from 'primevue/dialog'
import InputNumber from 'primevue/inputnumber'
import InputText from 'primevue/inputtext'
import Select from 'primevue/select'
import Textarea from 'primevue/textarea'
import { useConfirm } from 'primevue/useconfirm'
import { useToast } from 'primevue/usetoast'
import StateView, { stateForError, type StateKind } from '@/components/common/StateView.vue'
import OperationsAreaHeader from '@/components/operations/OperationsAreaHeader.vue'
import { moduleEnabled } from '@/composables/useClientConfiguration'
import { equipmentApi } from '@/api/equipment'
import { membersApi } from '@/api/members'
import { formatTime, fromLocalInput, operationsApi, toLocalInput, type Operation, type OperationListRow } from '@/api/operations'
import { useAuthStore } from '@/stores/auth'
import { useDepartmentsStore } from '@/stores/departments'
import { classifyApiError, getApiErrorMessage } from '@/utils/apiError'

const auth = useAuthStore()
const departmentsStore = useDepartmentsStore()
const route = useRoute()
const router = useRouter()
const toast = useToast()
const confirmDialog = useConfirm()
const rows = ref<OperationListRow[]>([])
const state = ref<StateKind | null>('loading')
const current = ref<Operation | null>(null)
const busy = ref(false)
const reason = ref('')
const quickOpen = ref(false)
const departments = computed(() => departmentsStore.departments)
const quick = reactive({ keyword: '', street: '', city: '', department: departmentsStore.activeDepartmentId ?? departmentsStore.departments[0]?.id ?? null })
const mayAdd = computed(() => auth.hasPerm('operations.add_operation'))
// Vehicles, breathing apparatus and used equipment come from Geräte & PSA; without that module only existing lines show.
const equipmentOn = computed(() => moduleEnabled('equipment'))
const running = computed(() => (current.value ? [] : rows.value.filter((row) => row.status === 'open')))
const locked = computed(() => current.value?.status === 'finalized')
const editable = computed(() => Boolean(current.value && (locked.value ? current.value.may.finalize : current.value.may.change)))
const respiratoryOpen = computed(() => current.value?.people.filter((p) => p.respiratory && !p.confirmed_at).length ?? 0)

const basics = reactive({ keyword: '', kind: '', number: '', leader: '', alarm_at: '', ended_at: '', place_object: '', street: '', city: '', situation: '', cause: '', rescued_people: null as number | null, report: '' })
function fillBasics(op: Operation) {
  Object.assign(basics, {
    keyword: op.keyword, kind: op.kind, number: op.number, leader: op.leader, alarm_at: toLocalInput(op.alarm_at), ended_at: toLocalInput(op.ended_at),
    place_object: op.place_object, street: op.street, city: op.city, situation: op.situation, cause: op.cause, rescued_people: op.rescued_people, report: op.report,
  })
}

const vehicleOptions = ref<{ id: number; label: string }[]>([])
const memberOptions = ref<{ id: number; label: string }[]>([])
const pickVehicle = ref<number | null>(null)
const pickMember = ref<number | null>(null)
const pickRespiratory = ref(false)
const code = ref('')
const diaryText = ref('')

async function load() {
  try {
    rows.value = (await operationsApi.list()).data
    state.value = null
  } catch (error) {
    state.value = stateForError(classifyApiError(error))
  }
}

function show(op: Operation) {
  current.value = op
  fillBasics(op)
  reason.value = ''
}

async function open(id: number) {
  try {
    show((await operationsApi.get(id)).data)
    void router.replace({ query: { id: String(id) } })
    await loadPickers()
  } catch (error) {
    toast.add({ severity: 'error', summary: 'Einsatz nicht geladen', detail: getApiErrorMessage(error, 'Bitte erneut versuchen.'), life: 4000 })
  }
}

let pickersLoaded = false
async function loadPickers() {
  if (pickersLoaded || !current.value) return
  pickersLoaded = true
  try {
    const [vehicles, members] = await Promise.all([
      equipmentOn.value ? equipmentApi.assets({ kind: 'vehicle', limit: 200 }) : Promise.resolve(null),
      membersApi.list({ department: current.value.department, page_size: 500 } as never),
    ])
    vehicleOptions.value = (vehicles?.data.results ?? []).map((v) => ({ id: v.id, label: [v.name, v.plate].filter(Boolean).join(' · ') }))
    memberOptions.value = members.data.results.map((m) => ({ id: m.id, label: `${m.name} ${m.lastname}`.trim() }))
  } catch {
    pickersLoaded = false
  }
}

async function run(action: () => Promise<{ data: Operation }>, success?: string) {
  busy.value = true
  try {
    const { data } = await action()
    show(data)
    if (success) toast.add({ severity: 'success', summary: success, life: 2500 })
    await load()
    return data
  } catch (error) {
    toast.add({ severity: 'error', summary: 'Nicht gespeichert', detail: getApiErrorMessage(error, 'Bitte Eingaben prüfen.'), life: 5000 })
    return null
  } finally {
    busy.value = false
  }
}

function saveBasics() {
  const op = current.value
  if (!op) return
  void run(
    () => operationsApi.update(op.id, { ...basics, alarm_at: fromLocalInput(basics.alarm_at) ?? op.alarm_at, ended_at: fromLocalInput(basics.ended_at), ...(locked.value ? { reason: reason.value } : {}) }),
    'Gespeichert'
  )
}

function addLine(line: 'people' | 'vehicles' | 'equipment', data: Record<string, unknown>) {
  const op = current.value
  if (op) void run(() => operationsApi.addLine(op.id, line, { ...data, ...(locked.value ? { reason: reason.value } : {}) }))
}
function removeLine(line: 'people' | 'vehicles' | 'equipment', lineId: number) {
  const op = current.value
  if (op) void run(() => operationsApi.removeLine(op.id, line, lineId, reason.value))
}
function addPerson() {
  addLine('people', { member: pickMember.value, respiratory: pickRespiratory.value })
  pickMember.value = null
  pickRespiratory.value = false
}
async function addByCode() {
  try {
    const asset = (await equipmentApi.lookup(code.value.trim())).data
    addLine('equipment', { asset: asset.id })
    code.value = ''
  } catch {
    toast.add({ severity: 'warn', summary: 'Kein Stück mit dieser Kennung gefunden', life: 3000 })
  }
}
function addDiary() {
  const op = current.value
  if (!op) return
  void run(() => operationsApi.diary(op.id, { message: diaryText.value.trim(), ...(locked.value ? { reason: reason.value } : {}) }))
  diaryText.value = ''
}
function confirm(ids: number[]) {
  const op = current.value
  if (op) void run(() => operationsApi.confirm(op.id, ids), 'Bestätigt')
}
function finalize() {
  const op = current.value
  if (!op) return
  confirmDialog.require({
    header: 'Einsatz abschließen?',
    message: respiratoryOpen.value
      ? `${respiratoryOpen.value} Atemschutz-Einträge sind noch unbestätigt und werden mit dem Abschluss bestätigt. Danach sind Änderungen nur mit Begründung möglich.`
      : 'Danach sind Änderungen nur mit Begründung möglich. Eingesetzte Geräte werden zur Prüfung vorgemerkt.',
    acceptLabel: 'Abschließen',
    rejectLabel: 'Abbrechen',
    accept: async () => {
      const data = await run(() => operationsApi.finalize(op.id, true), 'Abgeschlossen')
      if (data?.checks_requested) toast.add({ severity: 'info', summary: `${data.checks_requested} Geräte zur Prüfung vorgemerkt`, life: 4000 })
    },
  })
}

async function quickCreate() {
  busy.value = true
  try {
    const { data } = await operationsApi.create({ keyword: quick.keyword, street: quick.street, city: quick.city, department: quick.department ?? undefined })
    quickOpen.value = false
    Object.assign(quick, { keyword: '', street: '', city: '' })
    await load()
    await open(data.id)
  } catch (error) {
    toast.add({ severity: 'error', summary: 'Nicht angelegt', detail: getApiErrorMessage(error, 'Bitte erneut versuchen.'), life: 5000 })
  } finally {
    busy.value = false
  }
}

onMounted(async () => {
  await load()
  const wanted = Number(route.query.id)
  if (wanted) await open(wanted)
})
</script>

<style scoped>
.ops-page { display: grid; grid-template-columns: minmax(0, 1fr); gap: var(--jf-space-2); }
.running { display: flex; flex-wrap: wrap; align-items: center; gap: var(--jf-space-1-5); width: 100%; min-height: var(--jf-touch-target); padding: var(--jf-space-1-5) var(--jf-space-2); border: 1px solid var(--jf-color-danger); border-radius: var(--jf-radius-lg); background: var(--jf-color-danger-surface); color: var(--jf-color-text); font: inherit; font-size: var(--jf-text-sm); text-align: left; cursor: pointer; }
.running:focus-visible { outline: var(--jf-focus-ring); outline-offset: 2px; }
.running__dot { width: 10px; height: 10px; border-radius: 50%; background: var(--jf-color-danger); }
.running__text { flex: 1 1 18rem; }
.running__open { display: inline-flex; align-items: center; gap: var(--jf-space-0-5); color: var(--jf-color-danger); font-weight: var(--jf-weight-semibold); }
.ops {display: grid; grid-template-columns: minmax(0, 1fr); gap: var(--jf-space-2); align-items: start; }
@media (min-width: 1000px) { .ops--open { grid-template-columns: minmax(0, 22rem) minmax(0, 1fr); } }
@media (max-width: 999px) { .ops--open .list-card { display: none; } }
.card { display: grid; gap: var(--jf-space-1-5); padding: var(--jf-space-2); border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-lg); background: var(--jf-color-card); min-width: 0; }
.muted { margin: 0; color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); }
.rows { list-style: none; margin: 0; padding: 0; display: grid; }
.row { display: grid; gap: 2px; width: 100%; min-height: 3.25rem; padding: var(--jf-space-1); border: 0; border-top: 1px solid var(--jf-color-border); background: none; color: var(--jf-color-text); font: inherit; text-align: left; cursor: pointer; }
.row.is-open { background: var(--jf-color-selected); }
.row:focus-visible { outline: var(--jf-focus-ring); outline-offset: -2px; }
.row__name { font-size: var(--jf-text-sm); font-weight: var(--jf-weight-semibold); }
.badge { margin-left: var(--jf-space-1); padding: 0 8px; border-radius: 999px; font-size: var(--jf-text-xs); font-weight: var(--jf-weight-semibold); white-space: nowrap; }
.badge--open { background: var(--jf-color-warning-surface, var(--jf-color-ground)); color: var(--jf-color-warning, var(--jf-color-text)); }
.badge--done { background: var(--jf-color-success-surface); color: var(--jf-color-success); }
.detail__head { display: flex; gap: var(--jf-space-1); align-items: flex-start; }
.detail__title { flex: 1; min-width: 0; }
.detail__title h2 { margin: 0; font-size: var(--jf-text-xl); }
@media (min-width: 1000px) { .detail__back { display: none; } }
.hint { margin: 0; display: flex; gap: var(--jf-space-1); align-items: baseline; padding: var(--jf-space-1) var(--jf-space-1-5); border-radius: var(--jf-radius-md); background: var(--jf-color-ground); font-size: var(--jf-text-sm); color: var(--jf-color-text-muted); }
.block { display: grid; gap: var(--jf-space-1); padding-top: var(--jf-space-1); border-top: 1px solid var(--jf-color-border); }
.block h3 { margin: 0; font-size: var(--jf-text-md); }
.grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(min(12rem, 100%), 1fr)); gap: var(--jf-space-1-5); }
.field { display: grid; gap: 4px; align-content: start; font-size: var(--jf-text-sm); font-weight: var(--jf-weight-semibold); min-width: 0; }
.field--wide { grid-column: 1 / -1; }
.field :deep(input), .field :deep(textarea), .field :deep(.p-inputnumber), .field :deep(.p-select) { width: 100%; }
.actions, .add { display: flex; flex-wrap: wrap; gap: var(--jf-space-1); align-items: center; }
.grow, .reason { flex: 1 1 14rem; }
.check { display: inline-flex; align-items: center; gap: var(--jf-space-1); min-height: 2.75rem; font-size: var(--jf-text-sm); }
.lines { list-style: none; margin: 0; padding: 0; display: grid; gap: 2px; font-size: var(--jf-text-sm); }
.lines li { display: flex; align-items: center; justify-content: space-between; gap: var(--jf-space-1); min-height: 2.75rem; }
.person__main { display: grid; gap: 2px; flex: 1; min-width: 0; }
.as { display: inline-flex; flex-wrap: wrap; gap: 4px; align-items: center; font-size: var(--jf-text-xs); color: var(--jf-color-warning, var(--jf-color-text-muted)); }
.as--ok { color: var(--jf-color-success); }
.diary { margin: 0; padding-left: var(--jf-space-2); display: grid; gap: 4px; font-size: var(--jf-text-sm); }
.quick { display: grid; gap: var(--jf-space-1-5); }
</style>

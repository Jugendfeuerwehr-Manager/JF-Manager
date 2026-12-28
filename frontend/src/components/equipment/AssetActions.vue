<template>
  <div class="actions">
    <template v-if="canChange && asset.group.kind !== 'vehicle' && asset.status !== 'retired'">
      <Button v-if="asset.member" label="Rücknahme" icon="pi pi-arrow-left" severity="secondary" :loading="busy" @click="release" />
      <Button v-else-if="canPickMember" label="Ausgeben" icon="pi pi-arrow-right" :loading="busy" @click="assignOpen = true" />
      <Select
        :model-value="asset.status"
        :options="statusOptions"
        option-label="label"
        option-value="value"
        aria-label="Status ändern"
        class="status-select"
        @update:model-value="changeStatus"
      />
    </template>
    <Button
      v-if="asset.may?.inspect && asset.status !== 'retired'"
      label="Prüfung erfassen"
      icon="pi pi-check-square"
      :severity="asset.next_due && ['overdue', '7'].includes(asset.next_due.bucket) ? undefined : 'secondary'"
      @click="inspectOpen = true"
    />
    <Button
      v-if="asset.may?.inspect && asset.status !== 'retired'"
      label="Reparatur"
      icon="pi pi-wrench"
      :severity="['defect', 'workshop'].includes(asset.status) ? undefined : 'secondary'"
      :text="!['defect', 'workshop'].includes(asset.status)"
      @click="openRepair"
    />
    <Button v-if="canChange && asset.status === 'retired'" label="Reaktivieren" icon="pi pi-replay" severity="secondary" :loading="busy" @click="reactivate" />
    <template v-if="canChange">
      <Button label="Bearbeiten" icon="pi pi-pencil" severity="secondary" text @click="openEdit('edit')" />
      <Button
        type="button"
        icon="pi pi-ellipsis-h"
        severity="secondary"
        text
        rounded
        aria-label="Weitere Aktionen"
        aria-haspopup="true"
        :aria-controls="menuId"
        @click="menu?.toggle($event)"
      />
      <Menu :id="menuId" ref="menu" :model="menuItems" popup />
    </template>

    <InspectDialog v-if="inspectOpen" v-model:visible="inspectOpen" :asset="asset" @recorded="emit('changed', $event)" />
    <AssetEditDialog v-if="editMode" :visible="!!editMode" :mode="editMode" :asset="asset" @update:visible="editMode = $event ? editMode : null" @saved="onSaved" />

    <AppDialog v-model:visible="assignOpen" header="Stück ausgeben" :style="{ width: 'min(30rem, 96vw)' }">
      <form class="assign" @submit.prevent="assign">
        <label class="field">
          <span>An wen?</span>
          <AutoComplete
            v-model="person"
            :suggestions="suggestions"
            option-label="full_name"
            placeholder="Name eingeben"
            force-selection
            :delay="250"
            @complete="searchMembers"
          />
        </label>
        <label class="field">
          <span>Ausgegeben am</span>
          <InputText v-model="date" type="date" required />
        </label>
        <p class="hint">Die Ausgabe wird auch in MPF eingetragen (inkl. Ausrüstungsliste der Person).</p>
        <div class="assign__buttons">
          <Button label="Abbrechen" text severity="secondary" type="button" @click="assignOpen = false" />
          <Button label="Ausgeben" type="submit" :disabled="!person?.id" :loading="busy" />
        </div>
      </form>
    </AppDialog>

    <AppDialog v-model:visible="retireOpen" :header="`${asset.name} aussondern`" :style="{ width: 'min(30rem, 96vw)' }">
      <form class="assign" @submit.prevent="retire">
        <fieldset class="reasons">
          <legend>Grund</legend>
          <div class="chips" role="radiogroup" aria-label="Grund">
            <button
              v-for="option in reasonOptions"
              :key="option"
              type="button"
              role="radio"
              class="chip"
              :class="{ 'chip--on': reason === option }"
              :aria-checked="reason === option"
              @click="reason = reason === option ? '' : option"
            >{{ option }}</button>
          </div>
          <InputText v-model="reason" maxlength="30" placeholder="oder eigenen Grund eingeben" aria-label="Grund" />
        </fieldset>
        <label class="field">
          <span>Ausgesondert am</span>
          <InputText v-model="retireDate" type="date" required />
        </label>
        <ul class="consequences">
          <li v-if="asset.member"><i class="pi pi-arrow-left" aria-hidden="true"></i>Ausgabe an {{ asset.member.name }} wird beendet</li>
          <li v-if="asset.vehicle"><i class="pi pi-truck" aria-hidden="true"></i>Wird von {{ asset.vehicle.name }} abgeladen</li>
          <li v-if="asset.schedules.length"><i class="pi pi-calendar-times" aria-hidden="true"></i>{{ asset.schedules.length === 1 ? 'Die Prüffrist entfällt' : `${asset.schedules.length} Prüffristen entfallen` }}</li>
          <li><i class="pi pi-history" aria-hidden="true"></i>Verlauf bleibt erhalten, Reaktivieren jederzeit möglich</li>
        </ul>
        <div class="assign__buttons">
          <Button label="Abbrechen" text severity="secondary" type="button" @click="retireOpen = false" />
          <Button label="Aussondern" severity="danger" type="submit" :loading="busy" />
        </div>
      </form>
    </AppDialog>

    <AppDialog v-model:visible="repairOpen" :header="`Reparatur: ${asset.name}`" :style="{ width: 'min(30rem, 96vw)' }">
      <form class="assign" @submit.prevent="saveRepair">
        <label class="field"><span>Was wurde gemacht?</span>
          <InputText v-model="repair.title" maxlength="40" placeholder="z. B. Ventil getauscht" autofocus />
        </label>
        <label class="field"><span>Datum</span><InputText v-model="repair.date" type="date" /></label>
        <label class="field"><span>Wo / Firma</span><InputText v-model="repair.place" maxlength="60" placeholder="optional" /></label>
        <label class="field"><span>Bemerkung</span><Textarea v-model="repair.notes" rows="2" auto-resize /></label>
        <label class="repair__done"><Checkbox v-model="repair.done" binary input-id="repair-done" /> <span>Erledigt – Stück ist wieder einsatzbereit</span></label>
        <p class="muted-text">Wird in MPF als Reparatur eingetragen. Ein offener Werkstattauftrag rutscht nach „Fertig“.</p>
        <div class="assign__buttons">
          <Button label="Abbrechen" text severity="secondary" type="button" @click="repairOpen = false" />
          <Button label="Speichern" type="submit" :disabled="!repair.title.trim()" :loading="busy" />
        </div>
      </form>
    </AppDialog>
  </div>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import AutoComplete from 'primevue/autocomplete'
import Button from 'primevue/button'
import Checkbox from 'primevue/checkbox'
import AppDialog from '@/components/common/AppDialog.vue'
import InputText from 'primevue/inputtext'
import Textarea from 'primevue/textarea'
import Menu from 'primevue/menu'
import Select from 'primevue/select'
import { useToast } from 'primevue/usetoast'
import { catalogsApi } from '@/api/catalogs'
import { equipmentApi } from '@/api/equipment'
import AssetEditDialog from '@/components/equipment/AssetEditDialog.vue'
import InspectDialog from '@/components/equipment/InspectDialog.vue'
import { membersApi } from '@/api/members'
import { useAuthStore } from '@/stores/auth'
import type { AssetDetail, AssetStatus } from '@/types/equipment'
import { getApiErrorMessage } from '@/utils/apiError'

const props = defineProps<{ asset: AssetDetail; presetMember?: { id: number; full_name: string } }>()
const emit = defineEmits<{ changed: [asset: AssetDetail] }>()
const auth = useAuthStore()
const toast = useToast()

// Per piece from the server (department + equipment-group restriction); global right as fallback for list rows.
const canChange = computed(() => props.asset.may?.change ?? auth.hasPerm('equipment.change_asset'))
const canPickMember = computed(() => Boolean(props.presetMember) || auth.hasPerm('members.view_member'))
const busy = ref(false)
const assignOpen = ref(false)
const inspectOpen = ref(false)
const retireOpen = ref(false)
const editMode = ref<'edit' | 'copy' | null>(null)
const menu = ref<InstanceType<typeof Menu> | null>(null)
const menuId = `asset-menu-${props.asset.id}`
const person = ref<{ id: number; full_name: string } | null>(props.presetMember ?? null)
const suggestions = ref<{ id: number; full_name: string }[]>([])
const today = () => new Date().toISOString().slice(0, 10)
const date = ref(today())
const retireDate = ref(today())
const reason = ref('')
// Gründe aus der Auswahlliste der Gruppe (MPF <G>_AKTIV_GRUND), ergänzt um die üblichen
const reasonOptions = ref(['Alter', 'Defekt', 'Verschleiß', 'Verlust'])
async function loadReasons() {
  const key = `${props.asset.group.code}_AKTIV_GRUND`
  try {
    const listed = (await catalogsApi.suggestions([key])).data[key] ?? []
    const merged = [...listed]
    for (const value of reasonOptions.value) if (!merged.some((v) => v.toLowerCase() === value.toLowerCase())) merged.push(value)
    reasonOptions.value = merged.slice(0, 8)
  } catch {
    /* Standardgründe bleiben */
  }
}
const statusOptions: { value: AssetStatus; label: string }[] = [
  { value: 'ready', label: 'Einsatzbereit' },
  { value: 'defect', label: 'Defekt' },
  { value: 'workshop', label: 'In der Werkstatt' },
]
const menuItems = computed(() => [
  { label: 'Ähnliches Stück anlegen', icon: 'pi pi-clone', command: () => openEdit('copy') },
  ...(props.asset.status !== 'retired'
    ? [{ separator: true }, { label: 'Aussondern …', icon: 'pi pi-trash', class: 'menu-danger', command: openRetire }]
    : []),
])

function openEdit(mode: 'edit' | 'copy') {
  editMode.value = mode
}
function openRetire() {
  void loadReasons()
  reason.value = props.asset.status === 'defect' ? 'Defekt' : ''
  retireDate.value = today()
  retireOpen.value = true
}
function onSaved(saved: AssetDetail) {
  emit('changed', saved)
}

async function searchMembers(event: { query: string }) {
  const response = await membersApi.list({ search: event.query, limit: 10 })
  suggestions.value = response.data.results.map((member) => ({ id: member.id, full_name: member.full_name }))
}

async function run(action: () => Promise<{ data: AssetDetail }>, message: string) {
  busy.value = true
  try {
    const response = await action()
    emit('changed', response.data)
    toast.add({ severity: 'success', summary: message, life: 2500 })
    return true
  } catch (error) {
    toast.add({ severity: 'error', summary: 'Nicht gespeichert', detail: getApiErrorMessage(error, 'Bitte erneut versuchen.'), life: 8000 })
    return false
  } finally {
    busy.value = false
  }
}

async function assign() {
  if (!person.value?.id) return
  const target = person.value
  if (await run(() => equipmentApi.assign(props.asset.id, target.id, date.value), `Ausgegeben an ${target.full_name}`)) assignOpen.value = false
}
function release() {
  void run(() => equipmentApi.release(props.asset.id), 'Zurückgenommen')
}
function changeStatus(status: AssetStatus) {
  if (status !== props.asset.status) void run(() => equipmentApi.update(props.asset.id, { status }), 'Status geändert')
}
async function retire() {
  const payload = { date: retireDate.value, reason: reason.value.trim() }
  if (await run(() => equipmentApi.retire(props.asset.id, payload), 'Ausgesondert')) retireOpen.value = false
}
function reactivate() {
  void run(() => equipmentApi.reactivate(props.asset.id), 'Wieder im Bestand')
}

const repairOpen = ref(false)
const repair = ref({ title: '', date: today(), place: '', notes: '', done: true })
function openRepair() {
  repair.value = { title: '', date: today(), place: '', notes: '', done: true }
  repairOpen.value = true
}
async function saveRepair() {
  const payload = { ...repair.value, title: repair.value.title.trim(), place: repair.value.place.trim() }
  if (await run(() => equipmentApi.repair(props.asset.id, payload), 'Reparatur erfasst')) repairOpen.value = false
}

defineExpose({ openAssign: () => (assignOpen.value = true) })
</script>

<style scoped>
.actions { display: flex; flex-wrap: wrap; align-items: center; gap: var(--jf-space-1); }
.status-select { min-width: 12rem; }
.hint { flex-basis: 100%; margin: 0; display: flex; gap: var(--jf-space-1); align-items: baseline; font-size: var(--jf-text-xs); color: var(--jf-color-text-muted); }
.assign { display: grid; gap: var(--jf-space-2); }
.field { display: grid; gap: var(--jf-space-0-5); font-size: var(--jf-text-sm); font-weight: var(--jf-weight-semibold); }
.field :deep(.p-autocomplete), .field :deep(input) { width: 100%; }
.assign__buttons { display: flex; justify-content: flex-end; gap: var(--jf-space-1); }
.reasons { margin: 0; padding: 0; border: 0; display: grid; gap: var(--jf-space-1); }
.reasons legend { padding: 0; margin-bottom: var(--jf-space-0-5); font-size: var(--jf-text-sm); font-weight: var(--jf-weight-semibold); }
.reasons :deep(input) { width: 100%; }
.chips { display: flex; flex-wrap: wrap; gap: var(--jf-space-1); }
.chip { min-height: 2.5rem; padding: 0 var(--jf-space-1-5); border: 1px solid var(--jf-color-border); border-radius: 999px; background: var(--jf-color-card); color: var(--jf-color-text); font: inherit; font-size: var(--jf-text-sm); cursor: pointer; }
.chip:focus-visible { outline: var(--jf-focus-ring); outline-offset: 2px; }
.chip--on { border-color: var(--jf-color-primary); background: var(--jf-color-selected); color: var(--jf-color-primary); font-weight: var(--jf-weight-semibold); }
.repair__done { display: flex; align-items: center; gap: var(--jf-space-1); font-size: var(--jf-text-sm); }
.muted-text { margin: 0; font-size: var(--jf-text-xs); color: var(--jf-color-text-muted); }
.field :deep(textarea) { width: 100%; }
.consequences { list-style: none; margin: 0; padding: var(--jf-space-1-5); display: grid; gap: var(--jf-space-1); border-radius: var(--jf-radius-md); background: var(--jf-color-ground); font-size: var(--jf-text-sm); }
.consequences li { display: flex; gap: var(--jf-space-1); align-items: baseline; }
.consequences i { color: var(--jf-color-text-muted); }
:global(.menu-danger .p-menu-item-label), :global(.menu-danger .p-menu-item-icon) { color: var(--jf-color-danger); }
</style>

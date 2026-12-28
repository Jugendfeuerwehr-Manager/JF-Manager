<template>
  <AppDialog :visible="visible" :header="data ? `Set: ${data.name}` : 'Set'" :style="{ width: 'min(40rem, 96vw)' }" @update:visible="emit('update:visible', $event)">
    <StateView v-if="state" :kind="state" @retry="load" />
    <div v-else-if="data" class="set">
      <p class="muted">Die Stücke werden zusammen ausgegeben und zurückgenommen. Jedes bleibt einzeln (auch in MPF).</p>

      <form v-if="canChange" class="row" @submit.prevent="saveMeta">
        <label class="field"><span>Name</span><InputText v-model="name" maxlength="100" /></label>
        <label class="field"><span>Barcode des Sets</span><InputText v-model="barcode" maxlength="60" placeholder="optional" /></label>
        <Button type="submit" label="Speichern" size="small" severity="secondary" :disabled="name.trim() === data.name && barcode.trim() === data.barcode" />
      </form>

      <ul class="members" aria-label="Stücke im Set">
        <li v-for="m in data.members" :key="m.id" class="member">
          <span class="member__text">
            <span class="member__name">{{ m.name }} <span class="mono">{{ m.number }}</span></span>
            <span class="muted small">{{ m.place_label || 'ohne Ort' }}</span>
          </span>
          <DueBadge v-if="m.next_due" :date="m.next_due.date" :bucket="m.next_due.bucket" />
          <Button v-if="canChange" icon="pi pi-arrow-right-arrow-left" text rounded size="small" severity="secondary" :aria-label="`${m.name} gegen ein anderes Stück tauschen`" v-tooltip.top="'Tauschen'" @click="startSwap(m.id)" />
          <Button v-if="canChange && data.members.length > 2" icon="pi pi-times" text rounded size="small" severity="secondary" :aria-label="`${m.name} aus dem Set nehmen`" @click="removeMember(m.id)" />
        </li>
      </ul>

      <form v-if="canChange && !swapOut" class="row" @submit.prevent="addMember">
        <label class="field"><span>Stück hinzufügen (scannen oder Nummer)</span>
          <InputText v-model="addCode" autocomplete="off" placeholder="z. B. GSO-0012" />
        </label>
        <Button type="submit" label="Hinzufügen" icon="pi pi-plus" size="small" severity="secondary" :disabled="!addCode.trim()" :loading="busy" />
      </form>

      <section v-if="canChange" class="carrier" aria-labelledby="set-carrier-title">
        <h3 id="set-carrier-title">Träger</h3>
        <p v-if="carrier" class="muted">Ausgegeben an <strong>{{ carrier }}</strong></p>
        <p v-else class="muted">Nicht ausgegeben.</p>
        <div class="row">
          <template v-if="carrier">
            <Button label="Ganzes Set zurücknehmen" icon="pi pi-arrow-left" size="small" severity="secondary" :loading="busy" @click="releaseAll" />
          </template>
          <form v-else-if="canPickMember" class="row grow" @submit.prevent="assignAll">
            <label class="field"><span>Ausgeben an</span>
              <AutoComplete v-model="person" :suggestions="suggestions" option-label="full_name" placeholder="Name eingeben" force-selection :delay="250" @complete="searchMembers" />
            </label>
            <Button type="submit" label="Ausgeben" icon="pi pi-arrow-right" size="small" :disabled="!person || typeof person !== 'object'" :loading="busy" />
          </form>
        </div>
      </section>

      <form v-if="swapOut" class="swap" aria-labelledby="set-swap-title" @submit.prevent="swap">
        <h3 id="set-swap-title">{{ swapOutName }} tauschen</h3>
        <label class="field"><span>Ersatzstück (scannen oder Nummer, z. B. GSO-0012)</span>
          <InputText ref="swapInput" v-model="swapCode" autocomplete="off" />
        </label>
        <div class="row">
          <label class="field"><span>Das alte Stück …</span>
            <Select v-model="swapStatus" :options="swapStates" option-label="label" option-value="value" />
          </label>
          <label class="field"><span>Lagerort des alten Stücks</span><InputText v-model="swapLocation" maxlength="100" placeholder="unverändert" /></label>
        </div>
        <div class="buttons">
          <Button type="submit" label="Tauschen" icon="pi pi-arrow-right-arrow-left" :disabled="!swapCode.trim()" :loading="busy" />
          <Button label="Abbrechen" text severity="secondary" @click="swapOut = null" />
        </div>
        <p class="muted small">Das Ersatzstück übernimmt Platz und Träger im Set; das alte wird zurückgenommen{{ swapStatus === 'workshop' ? ' und landet in der Annahme der zuständigen Werkstatt' : '' }}.</p>
      </form>

      <section v-if="canInspect" class="inspect" aria-labelledby="set-inspect-title">
        <h3 id="set-inspect-title">Prüfung für alle Stücke</h3>
        <div class="row">
          <label class="field"><span>Prüfart</span>
            <Select v-model="code" :options="types" option-label="label" option-value="code" placeholder="Prüfart wählen" />
          </label>
          <label class="field"><span>Datum</span><InputText v-model="date" type="date" /></label>
        </div>
        <div class="buttons">
          <Button label="Alle bestanden" icon="pi pi-check" :disabled="!code" :loading="busy" @click="inspect('passed')" />
          <Button label="Mängel" icon="pi pi-exclamation-triangle" severity="danger" outlined :disabled="!code" :loading="busy" @click="inspect('failed')" />
        </div>
        <p class="muted small">Erfasst wird bei jedem Stück, das diese Prüfart hat; Messwerte bitte einzeln am Stück.</p>
      </section>

      <div class="foot">
        <RouterLink :to="{ name: 'equipment-labels', query: { ids: data.members.map((m) => m.id).join(','), ...(data.barcode ? { sets: String(data.id) } : {}) } }" class="p-button p-button-text p-button-secondary p-button-sm label-link">
          <i class="pi pi-qrcode" aria-hidden="true"></i> Etiketten
        </RouterLink>
        <Button v-if="canChange" label="Set auflösen" text severity="danger" size="small" @click="dissolve" />
      </div>
    </div>
  </AppDialog>
</template>

<script setup lang="ts">
import { computed, nextTick, onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'
import AutoComplete from 'primevue/autocomplete'
import Button from 'primevue/button'
import AppDialog from '@/components/common/AppDialog.vue'
import InputText from 'primevue/inputtext'
import Select from 'primevue/select'
import { useConfirm } from 'primevue/useconfirm'
import { useToast } from 'primevue/usetoast'
import StateView, { stateForError, type StateKind } from '@/components/common/StateView.vue'
import DueBadge from '@/components/equipment/DueBadge.vue'
import { equipmentApi } from '@/api/equipment'
import { membersApi } from '@/api/members'
import { useAuthStore } from '@/stores/auth'
import type { AssetSetData } from '@/types/equipment'
import { classifyApiError, getApiErrorMessage } from '@/utils/apiError'

const props = defineProps<{ visible: boolean; setId: number }>()
const emit = defineEmits<{ 'update:visible': [value: boolean]; changed: [] }>()
const toast = useToast()
const confirm = useConfirm()
const auth = useAuthStore()
const canChange = auth.hasPerm('equipment.change_asset')
const canInspect = auth.hasPerm('equipment.add_assetinspection')
const data = ref<AssetSetData | null>(null)
const state = ref<StateKind | null>('loading')
const busy = ref(false)
const name = ref('')
const barcode = ref('')
const code = ref<string | null>(null)
const date = ref(new Date().toISOString().slice(0, 10))
const types = ref<{ code: string; label: string }[]>([])

async function load() {
  try {
    data.value = (await equipmentApi.set(props.setId)).data
    name.value = data.value.name
    barcode.value = data.value.barcode
    state.value = null
    // Prüfarten aller Gerätegruppen im Set (je Gruppe einmal abfragen), nach Kurzname zusammengefasst
    const byGroup = new Map(data.value.members.map((m) => [m.group.code, m.id]))
    const lists = await Promise.all([...byGroup.values()].map((id) => equipmentApi.inspectionTypes(id)))
    const seen = new Map<string, string>()
    for (const list of lists) for (const t of list.data) if (!seen.has(t.code.toUpperCase())) seen.set(t.code.toUpperCase(), t.name)
    types.value = [...seen.entries()].map(([c, label]) => ({ code: c, label }))
    code.value = types.value[0]?.code ?? null
  } catch (error) {
    state.value = stateForError(classifyApiError(error))
  }
}

async function update(payload: Parameters<typeof equipmentApi.updateSet>[1]) {
  try {
    data.value = (await equipmentApi.updateSet(props.setId, payload)).data
    emit('changed')
  } catch (error) {
    toast.add({ severity: 'error', summary: 'Nicht gespeichert', detail: getApiErrorMessage(error, 'Bitte erneut versuchen.'), life: 8000 })
  }
}
const swapOut = ref<number | null>(null)
const swapCode = ref('')
const swapStatus = ref<'' | 'workshop'>('workshop')
const swapLocation = ref('')
const swapInput = ref<{ $el: HTMLInputElement } | null>(null)
const swapStates = [
  { value: 'workshop', label: 'in die Werkstatt geben' },
  { value: '', label: 'zurück ins Lager' },
]
const swapOutName = computed(() => data.value?.members.find((m) => m.id === swapOut.value)?.name ?? '')

async function startSwap(id: number) {
  swapOut.value = id
  swapCode.value = ''
  swapLocation.value = ''
  await nextTick()
  swapInput.value?.$el?.focus()
}

async function swap() {
  if (!swapOut.value || !swapCode.value.trim()) return
  busy.value = true
  try {
    const { data: replacement } = await equipmentApi.lookup(swapCode.value.trim())
    const payload: Parameters<typeof equipmentApi.swapSetMember>[1] = { out: swapOut.value, in: replacement.id, status: swapStatus.value }
    if (swapLocation.value.trim()) payload.location = swapLocation.value.trim()
    data.value = (await equipmentApi.swapSetMember(props.setId, payload)).data
    toast.add({ severity: 'success', summary: 'Getauscht', detail: `${replacement.name} ${replacement.number} ist jetzt im Set.`, life: 4000 })
    swapOut.value = null
    emit('changed')
  } catch (error) {
    toast.add({ severity: 'error', summary: 'Nicht getauscht', detail: getApiErrorMessage(error, 'Stück nicht gefunden.'), life: 8000 })
  } finally {
    busy.value = false
  }
}

const addCode = ref('')
async function addMember() {
  if (!addCode.value.trim()) return
  busy.value = true
  try {
    const { data: piece } = await equipmentApi.lookup(addCode.value.trim())
    if (piece.bundle) throw new Error(`${piece.name} gehört schon zum Set „${piece.bundle.name}“.`)
    await update({ add: [piece.id] })
    addCode.value = ''
  } catch (error) {
    const detail = error instanceof Error && !('isAxiosError' in error) ? error.message : getApiErrorMessage(error, 'Stück nicht gefunden.')
    toast.add({ severity: 'error', summary: 'Nicht hinzugefügt', detail, life: 8000 })
  } finally {
    busy.value = false
  }
}

// Träger: normalerweise eine Person für alle Stücke; uneinheitliche Ausgabe zeigt alle Namen
const carrier = computed(() => {
  const names = [...new Set((data.value?.members ?? []).map((m) => m.member?.name).filter(Boolean))]
  return names.join(', ')
})
const canPickMember = auth.hasPerm('members.view_member')
const person = ref<{ id: number; full_name: string } | string | null>(null)
const suggestions = ref<{ id: number; full_name: string }[]>([])
async function searchMembers(event: { query: string }) {
  const response = await membersApi.list({ search: event.query, limit: 10 })
  suggestions.value = response.data.results.map((member) => ({ id: member.id, full_name: member.full_name }))
}
async function runCarrier(call: () => Promise<{ data: { changed: number[]; skipped: number[] } }>, done: string) {
  busy.value = true
  try {
    const { data: res } = await call()
    toast.add({ severity: res.skipped.length ? 'warn' : 'success', summary: done, detail: res.skipped.length ? `${res.skipped.length} Stück(e) ohne Recht übersprungen` : undefined, life: 4000 })
    person.value = null
    await load()
    emit('changed')
  } catch (error) {
    toast.add({ severity: 'error', summary: 'Nicht gespeichert', detail: getApiErrorMessage(error, 'Bitte erneut versuchen.'), life: 8000 })
  } finally {
    busy.value = false
  }
}
function assignAll() {
  const p = person.value
  if (!p || typeof p !== 'object') return
  void runCarrier(() => equipmentApi.assignSet(props.setId, p.id), `Set an ${p.full_name} ausgegeben`)
}
const releaseAll = () => runCarrier(() => equipmentApi.releaseSet(props.setId), 'Set zurückgenommen')

const saveMeta = () => update({ name: name.value.trim(), barcode: barcode.value.trim() })
const removeMember = (id: number) => update({ remove: [id] })

async function inspect(result: 'passed' | 'failed') {
  if (!code.value) return
  busy.value = true
  try {
    const { data: res } = await equipmentApi.setInspect(props.setId, { code: code.value, date: date.value, result })
    const skipped = res.results.filter((r) => r.status !== 'recorded').length
    toast.add({ severity: skipped ? 'warn' : 'success', summary: `${res.recorded} Prüfungen erfasst`, detail: skipped ? `${skipped} Stück(e) ohne diese Prüfart oder ohne Recht` : undefined, life: 4000 })
    await load()
    emit('changed')
  } catch (error) {
    toast.add({ severity: 'error', summary: 'Nicht erfasst', detail: getApiErrorMessage(error, 'Bitte erneut versuchen.'), life: 8000 })
  } finally {
    busy.value = false
  }
}

function dissolve() {
  confirm.require({
    header: 'Set auflösen?',
    message: 'Die Stücke bleiben mit ihren Daten erhalten und werden wieder einzeln ausgegeben.',
    acceptLabel: 'Auflösen',
    rejectLabel: 'Abbrechen',
    acceptClass: 'p-button-danger',
    accept: async () => {
      await equipmentApi.deleteSet(props.setId)
      emit('changed')
      emit('update:visible', false)
    },
  })
}

onMounted(load)
</script>

<style scoped>
.set { display: grid; gap: var(--jf-space-1-5); }
.muted { margin: 0; color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); }
.small { font-size: var(--jf-text-xs); }
.row { display: flex; flex-wrap: wrap; gap: var(--jf-space-1); align-items: flex-end; }
.field { flex: 1 1 12rem; display: grid; gap: 4px; font-size: var(--jf-text-sm); font-weight: var(--jf-weight-semibold); }
.field :deep(input), .field :deep(.p-select) { width: 100%; }
.members { list-style: none; margin: 0; padding: 0; }
.member { display: flex; align-items: center; gap: var(--jf-space-1); min-height: 3rem; border-top: 1px solid var(--jf-color-border); }
.member__text { flex: 1; display: grid; min-width: 0; }
.member__name { font-weight: var(--jf-weight-semibold); font-size: var(--jf-text-sm); }
.mono { font-family: ui-monospace, Consolas, monospace; font-size: var(--jf-text-xs); color: var(--jf-color-text-muted); }
.swap { display: grid; gap: var(--jf-space-1); padding: var(--jf-space-1-5); border-radius: var(--jf-radius-md); border: 1px solid var(--jf-color-border); }
.swap h3 { margin: 0; font-size: var(--jf-text-base); }
.carrier { display: grid; gap: var(--jf-space-1); }
.carrier h3 { margin: 0; font-size: var(--jf-text-base); }
.grow { flex: 1 1 100%; }
.field :deep(.p-autocomplete) { width: 100%; }
.inspect { display: grid; gap: var(--jf-space-1); padding: var(--jf-space-1-5); border-radius: var(--jf-radius-md); background: var(--jf-color-ground); }
.inspect h3 { margin: 0; font-size: var(--jf-text-base); }
.buttons { display: flex; flex-wrap: wrap; gap: var(--jf-space-1); }
.foot { display: flex; justify-content: space-between; align-items: center; }
.label-link { display: inline-flex; align-items: center; gap: 6px; text-decoration: none; }
</style>

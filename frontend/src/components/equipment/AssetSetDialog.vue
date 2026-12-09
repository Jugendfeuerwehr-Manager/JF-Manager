<template>
  <Dialog :visible="visible" modal :header="data ? `Set: ${data.name}` : 'Set'" :style="{ width: 'min(40rem, 96vw)' }" @update:visible="emit('update:visible', $event)">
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
          <Button v-if="canChange && data.members.length > 2" icon="pi pi-times" text rounded size="small" severity="secondary" :aria-label="`${m.name} aus dem Set nehmen`" @click="removeMember(m.id)" />
        </li>
      </ul>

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

      <div v-if="canChange" class="foot">
        <Button label="Set auflösen" text severity="danger" size="small" @click="dissolve" />
      </div>
    </div>
  </Dialog>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'
import Button from 'primevue/button'
import Dialog from 'primevue/dialog'
import InputText from 'primevue/inputtext'
import Select from 'primevue/select'
import { useConfirm } from 'primevue/useconfirm'
import { useToast } from 'primevue/usetoast'
import StateView, { stateForError, type StateKind } from '@/components/common/StateView.vue'
import DueBadge from '@/components/equipment/DueBadge.vue'
import { equipmentApi } from '@/api/equipment'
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
    toast.add({ severity: 'error', summary: 'Nicht gespeichert', detail: getApiErrorMessage(error, 'Bitte erneut versuchen.'), life: 5000 })
  }
}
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
    toast.add({ severity: 'error', summary: 'Nicht erfasst', detail: getApiErrorMessage(error, 'Bitte erneut versuchen.'), life: 5000 })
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
.inspect { display: grid; gap: var(--jf-space-1); padding: var(--jf-space-1-5); border-radius: var(--jf-radius-md); background: var(--jf-color-ground); }
.inspect h3 { margin: 0; font-size: var(--jf-text-base); }
.buttons { display: flex; flex-wrap: wrap; gap: var(--jf-space-1); }
.foot { display: flex; justify-content: flex-end; }
</style>

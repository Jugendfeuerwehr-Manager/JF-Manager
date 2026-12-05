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
    <InspectDialog v-if="inspectOpen" v-model:visible="inspectOpen" :asset="asset" @recorded="emit('changed', $event)" />
    <p v-if="readOnlyHint" class="hint"><i class="pi pi-info-circle" aria-hidden="true"></i>{{ readOnlyHint }}</p>

    <Dialog v-model:visible="assignOpen" modal header="Stück ausgeben" :style="{ width: 'min(30rem, 96vw)' }">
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
        <p class="hint">Bei Schutzkleidung wird die Ausgabe auch in MP-FEUER eingetragen.</p>
        <div class="assign__buttons">
          <Button label="Abbrechen" text severity="secondary" type="button" @click="assignOpen = false" />
          <Button label="Ausgeben" type="submit" :disabled="!person?.id" :loading="busy" />
        </div>
      </form>
    </Dialog>
  </div>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import AutoComplete from 'primevue/autocomplete'
import Button from 'primevue/button'
import Dialog from 'primevue/dialog'
import InputText from 'primevue/inputtext'
import Select from 'primevue/select'
import { useToast } from 'primevue/usetoast'
import { equipmentApi } from '@/api/equipment'
import InspectDialog from '@/components/equipment/InspectDialog.vue'
import { membersApi } from '@/api/members'
import { useAuthStore } from '@/stores/auth'
import type { AssetDetail, AssetStatus } from '@/types/equipment'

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
const person = ref<{ id: number; full_name: string } | null>(props.presetMember ?? null)
const suggestions = ref<{ id: number; full_name: string }[]>([])
const date = ref(new Date().toISOString().slice(0, 10))
const statusOptions: { value: AssetStatus; label: string }[] = [
  { value: 'ready', label: 'Einsatzbereit' },
  { value: 'defect', label: 'Defekt' },
  { value: 'workshop', label: 'In der Werkstatt' },
]
const readOnlyHint = computed(() =>
  props.asset.group.code !== 'KLD' && canChange.value
    ? 'Diese Gerätegruppe wird aus MP-FEUER nur gelesen; Änderungen hier bleiben im JF Manager.'
    : ''
)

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
  } catch {
    toast.add({ severity: 'error', summary: 'Nicht gespeichert', detail: 'Bitte erneut versuchen.', life: 4000 })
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
</style>

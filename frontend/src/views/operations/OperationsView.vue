<template>
  <div class="ops-page">
    <OperationsAreaHeader active="operations">
      <template v-if="mayAdd" #actions><Button label="Einsatz anlegen" icon="pi pi-bolt" @click="openDialog" /></template>
    </OperationsAreaHeader>
    <StateView v-if="store.loading && !store.rows.length" kind="loading" />
    <StateView v-else-if="store.loadError" :kind="stateForError(store.loadError)" @retry="store.fetchList()" />
    <StateView v-else-if="!store.rows.length" kind="empty" title="Noch keine Einsätze" :message="mayAdd ? 'Lege den ersten Einsatz mit dem Stichwort an, alles Weitere geht später.' : 'Sobald ein Einsatz angelegt ist, steht er hier.'" />
    <template v-else>
      <router-link v-for="row in store.running" :key="row.id" :to="detail(row)" class="running">
        <span class="running__dot" aria-hidden="true"></span>
        <span class="running__text"><strong>{{ titleOf(row) }} läuft</strong> · seit {{ formatTime(row.alarm_at) }} · {{ placeOf(row) }} · {{ crewOf(row) }}</span>
        <span class="running__open">Öffnen<i class="pi pi-arrow-right" aria-hidden="true"></i></span>
      </router-link>
      <section v-if="closed.length" class="list" aria-label="Abgeschlossene Einsätze">
        <router-link v-for="row in closed" :key="row.id" :to="detail(row)" class="entry">
          <strong>{{ titleOf(row) }}<span v-if="row.number" class="muted"> Nr. {{ row.number }}</span></strong>
          <span class="muted">{{ [formatTime(row.alarm_at), row.kind, placeOf(row), crewOf(row)].filter(Boolean).join(' · ') }}</span>
        </router-link>
      </section>
    </template>

    <AppDialog kind="short" v-model:visible="dialog" header="Einsatz anlegen" :style="{ width: 'min(28rem, 96vw)' }">
      <form class="quick" @submit.prevent="create">
        <label class="field">Alarmstichwort<InputText v-model="form.keyword" maxlength="30" autofocus placeholder="z. B. B 3 Zimmerbrand" /></label>
        <label class="field">Straße<InputText v-model="form.street" maxlength="60" /></label>
        <label class="field">Ort<InputText v-model="form.city" maxlength="60" /></label>
        <label v-if="departments.length > 1" class="field">Abteilung<Select v-model="form.department" :options="departments" option-label="name" option-value="id" /></label>
        <p class="muted">Als Alarmzeit gilt jetzt. Alles Weitere geht später.</p>
        <Message v-if="store.error" severity="error" :closable="false">{{ store.error }}</Message>
        <Button type="submit" label="Anlegen" icon="pi pi-bolt" :loading="store.busy" />
      </form>
    </AppDialog>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import Button from 'primevue/button'
import AppDialog from '@/components/common/AppDialog.vue'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import Select from 'primevue/select'
import { formatTime } from '@/api/operations'
import StateView, { stateForError } from '@/components/common/StateView.vue'
import OperationsAreaHeader from '@/components/operations/organisms/OperationsAreaHeader.vue'
import { useAuthStore } from '@/stores/auth'
import { useDepartmentsStore } from '@/stores/departments'
import { useOperationsStore } from '@/stores/operations'
import type { OperationListRow } from '@/types/operations'

const router = useRouter()
const store = useOperationsStore()
const departmentsStore = useDepartmentsStore()
const mayAdd = computed(() => useAuthStore().hasPerm('operations.add_operation'))
const departments = computed(() => departmentsStore.departments)
const closed = computed(() => store.rows.filter((row) => row.status !== 'open'))
const dialog = ref(false)
const form = reactive<{ keyword: string; street: string; city: string; department: number | undefined }>({ keyword: '', street: '', city: '', department: undefined })

const titleOf = (row: OperationListRow) => row.keyword || row.kind || 'Einsatz'
const placeOf = (row: OperationListRow) => [row.street, row.city].filter(Boolean).join(', ') || 'ohne Ort'
const crewOf = (row: OperationListRow) => (row.people_count === 1 ? '1 Kraft' : `${row.people_count} Kräfte`)
const detail = (row: OperationListRow) => ({ name: 'operation-detail', params: { id: String(row.id) } })

function openDialog() {
  store.error = null
  Object.assign(form, { keyword: '', street: '', city: '', department: departmentsStore.activeDepartmentId ?? departments.value[0]?.id })
  dialog.value = true
}
async function create() {
  const id = await store.create({ ...form })
  if (!id) return
  dialog.value = false
  await router.push({ name: 'operation-detail', params: { id: String(id) } })
}
onMounted(() => store.fetchList())
</script>

<style scoped>
.ops-page { display: grid; grid-template-columns: minmax(0, 1fr); gap: var(--jf-space-2); }
.running { display: flex; flex-wrap: wrap; align-items: center; gap: var(--jf-space-1-5); min-height: var(--jf-touch-target); padding: var(--jf-space-1-5) var(--jf-space-2); border: 1px solid var(--jf-color-danger); border-radius: var(--jf-radius-lg); background: var(--jf-color-danger-surface); color: var(--jf-color-text); font-size: var(--jf-text-sm); text-decoration: none; }
.running__dot { width: 10px; height: 10px; border-radius: 50%; background: var(--jf-color-danger); }
.running__text { flex: 1 1 18rem; }
.running__open { display: inline-flex; align-items: center; gap: var(--jf-space-0-5); color: var(--jf-color-danger); font-weight: var(--jf-weight-semibold); }
.list { display: grid; border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-lg); background: var(--jf-color-card); overflow: hidden; }
.entry { display: grid; gap: 2px; min-height: 3.5rem; padding: var(--jf-space-1-5) var(--jf-space-2); border-top: 1px solid var(--jf-color-border); color: var(--jf-color-text); font-size: var(--jf-text-sm); text-decoration: none; }
.entry:first-child { border-top: 0; }
.entry:hover { background: var(--surface-hover); }
.running:focus-visible, .entry:focus-visible { outline: var(--jf-focus-ring); outline-offset: -2px; }
.muted { margin: 0; color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); font-weight: 400; }
.quick { display: grid; gap: var(--jf-space-1-5); }
.field { display: grid; gap: 4px; font-size: var(--jf-text-sm); font-weight: var(--jf-weight-semibold); }
.field :deep(input), .field :deep(.p-select) { width: 100%; }
</style>

<template>
  <div class="briefings">
    <OperationsAreaHeader active="briefings">
      <template v-if="mayAdd" #actions><Button label="Neue Einweisung" icon="pi pi-plus" @click="edit(null)" /></template>
    </OperationsAreaHeader>
    <section class="card" aria-label="Einweisungen">
      <div v-if="due.length" class="due">
        <strong>Wiederholung fällig</strong>
        <span v-for="d in due" :key="d.id" class="due__item" :class="{ 'due__item--late': d.overdue }">{{ d.title }} · {{ formatDay(d.repeat_on) }}</span>
      </div>
      <StateView v-if="state" :kind="state" @retry="load" />
      <ul v-else class="rows">
        <li v-if="!items.length" class="muted">Noch keine Einweisungen.</li>
        <li v-for="b in items" :key="b.id" class="row">
          <button type="button" class="row__main" @click="edit(b)">
            <span class="row__name">{{ b.title }}</span>
            <span class="muted">{{ formatTime(b.starts_at) }}<template v-if="b.leader"> · {{ b.leader }}</template> · {{ b.participants?.length ?? 0 }} Teilnehmende · {{ answered(b) }} bestätigt</span>
          </button>
        </li>
      </ul>
    </section>

    <AppDialog :visible="Boolean(form)" :header="form?.id ? 'Einweisung bearbeiten' : 'Neue Einweisung'" :style="{ width: 'min(40rem, 96vw)' }" @update:visible="(v: boolean) => { if (!v) close() }">
      <form v-if="form" class="form" @submit.prevent="save">
        <label class="field"><span>Titel</span><InputText v-model="form.title" maxlength="50" required /></label>
        <div class="grid">
          <label class="field"><span>Art</span><InputText v-model="form.kind" maxlength="30" placeholder="z. B. Unterweisung" /></label>
          <label class="field"><span>Leitung</span><InputText v-model="form.leader" maxlength="30" /></label>
          <label class="field"><span>Beginn</span><InputText v-model="startsLocal" type="datetime-local" required /></label>
          <label class="field"><span>Wiederholung fällig am</span><InputText v-model="form.repeat_on" type="date" /></label>
          <label v-if="departments.length > 1 && !form.id" class="field"><span>Abteilung</span><Select v-model="form.department" :options="departments" option-label="name" option-value="id" /></label>
        </div>
        <label class="field"><span>Thema / Inhalt</span><Textarea v-model="form.topic" rows="3" auto-resize /></label>
        <label class="field">
          <span>Teilnehmende</span>
          <MultiSelect v-model="form.member_ids" :options="members" option-label="label" option-value="id" filter display="chip" placeholder="Mitglieder wählen" />
        </label>
        <ul v-if="form.participants?.length" class="answers">
          <li v-for="p in form.participants" :key="p.id">
            {{ p.member_name }}:
            <span :class="p.answer === 'yes' ? 'yes' : p.answer === 'no' ? 'no' : 'muted'">{{ p.answer === 'yes' ? 'verstanden' : p.answer === 'no' ? `Rückfrage${p.answer_text ? ': ' + p.answer_text : ''}` : 'noch keine Rückmeldung' }}</span>
          </li>
        </ul>
        <label class="field"><span>Protokoll</span><Textarea v-model="form.report" rows="3" auto-resize /></label>
        <div class="buttons">
          <Button v-if="form.id && mayDelete" label="Löschen" text severity="danger" type="button" @click="remove" />
          <span class="spacer"></span>
          <Button label="Abbrechen" text severity="secondary" type="button" @click="close" />
          <Button label="Speichern" type="submit" :loading="busy" />
        </div>
      </form>
    </AppDialog>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import Button from 'primevue/button'
import AppDialog from '@/components/common/AppDialog.vue'
import InputText from 'primevue/inputtext'
import MultiSelect from 'primevue/multiselect'
import Select from 'primevue/select'
import Textarea from 'primevue/textarea'
import { useToast } from 'primevue/usetoast'
import StateView, { stateForError, type StateKind } from '@/components/common/StateView.vue'
import OperationsAreaHeader from '@/components/operations/organisms/OperationsAreaHeader.vue'
import { membersApi } from '@/api/members'
import { formatTime, fromLocalInput, operationsApi, toLocalInput, type Briefing } from '@/api/operations'
import { linkedId, useLinkedRecord } from '@/composables/useLinkedRecord'
import { useAuthStore } from '@/stores/auth'
import { useDepartmentsStore } from '@/stores/departments'
import { classifyApiError, getApiErrorMessage } from '@/utils/apiError'
import { formatDay } from '@/utils/equipmentDue'

const auth = useAuthStore()
const route = useRoute()
const router = useRouter()
const departmentsStore = useDepartmentsStore()
const toast = useToast()
const items = ref<Briefing[]>([])
const due = ref<{ id: number; title: string; repeat_on: string; overdue: boolean }[]>([])
const members = ref<{ id: number; label: string }[]>([])
const state = ref<StateKind | null>('loading')
const busy = ref(false)
const form = ref<Briefing | null>(null)
const startsLocal = ref('')
const departments = computed(() => departmentsStore.departments)
const mayAdd = computed(() => auth.hasPerm('operations.add_briefing'))
const mayDelete = computed(() => auth.hasPerm('operations.delete_briefing'))
const answered = (b: Briefing) => (b.participants ?? []).filter((p) => p.answer === 'yes').length

async function load() {
  try {
    const [list, dueList] = await Promise.all([operationsApi.briefings(), operationsApi.dueBriefings()])
    items.value = list.data
    due.value = dueList.data
    state.value = null
  } catch (error) {
    state.value = stateForError(classifyApiError(error))
  }
}

async function edit(briefing: Briefing | null) {
  form.value = briefing
    ? { ...briefing, member_ids: (briefing.participants ?? []).map((p) => p.member) }
    : { department: departmentsStore.activeDepartmentId ?? departments.value[0]?.id ?? null, number: '', title: '', kind: 'Unterweisung', topic: '', starts_at: new Date().toISOString(), ends_at: null, repeat_on: null, leader: '', place: '', report: '', member_ids: [] }
  startsLocal.value = toLocalInput(form.value.starts_at)
  if (!members.value.length) {
    try {
      members.value = (await membersApi.list({ department: form.value.department, page_size: 500 } as never)).data.results.map((m) => ({ id: m.id, label: `${m.name} ${m.lastname}`.trim() }))
    } catch {
      members.value = []
    }
  }
}

async function save() {
  if (!form.value) return
  busy.value = true
  try {
    const { participants: _p, materials: _m, ...data } = form.value
    await operationsApi.saveBriefing({ ...data, starts_at: fromLocalInput(startsLocal.value) ?? data.starts_at, repeat_on: data.repeat_on || null })
    toast.add({ severity: 'success', summary: 'Gespeichert', life: 2500 })
    close()
    await load()
  } catch (error) {
    toast.add({ severity: 'error', summary: 'Nicht gespeichert', detail: getApiErrorMessage(error, 'Bitte Eingaben prüfen.'), life: 8000 })
  } finally {
    busy.value = false
  }
}

async function remove() {
  if (!form.value?.id) return
  await operationsApi.removeBriefing(form.value.id)
  close()
  await load()
}

function close() {
  form.value = null
  // Otherwise the same link would not open the briefing a second time.
  if (route.query.briefing) void router.replace({ query: { ...route.query, briefing: undefined } })
}

function openLinked(id: number | null) {
  const briefing = items.value.find((entry) => entry.id === id)
  if (briefing) void edit(briefing)
}
useLinkedRecord('briefing', () => form.value?.id, openLinked)

onMounted(async () => {
  await load()
  openLinked(linkedId(route.query.briefing))
})
</script>

<style scoped>
.briefings { display: grid; grid-template-columns: minmax(0, 1fr); gap: var(--jf-space-2); }
.card { display: grid; gap: var(--jf-space-1-5); padding: var(--jf-space-2); border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-lg); background: var(--jf-color-card); max-width: 60rem; }
.muted { margin: 0; color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); }
.due { display: flex; flex-wrap: wrap; gap: var(--jf-space-1); align-items: center; padding: var(--jf-space-1) var(--jf-space-1-5); border-radius: var(--jf-radius-md); background: var(--jf-color-ground); font-size: var(--jf-text-sm); }
.due__item--late { color: var(--jf-color-danger); font-weight: var(--jf-weight-semibold); }
.rows { list-style: none; margin: 0; padding: 0; display: grid; }
.row__main { display: grid; gap: 2px; width: 100%; min-height: 3rem; padding: var(--jf-space-1); border: 0; border-top: 1px solid var(--jf-color-border); background: none; color: var(--jf-color-text); font: inherit; text-align: left; cursor: pointer; }
.row__main:focus-visible { outline: var(--jf-focus-ring); outline-offset: -2px; }
.row__name { font-size: var(--jf-text-sm); font-weight: var(--jf-weight-semibold); }
.form { display: grid; gap: var(--jf-space-1-5); }
.grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(min(12rem, 100%), 1fr)); gap: var(--jf-space-1-5); }
.field { display: grid; gap: 4px; font-size: var(--jf-text-sm); font-weight: var(--jf-weight-semibold); min-width: 0; }
.field :deep(input), .field :deep(textarea), .field :deep(.p-select), .field :deep(.p-multiselect) { width: 100%; }
.answers { margin: 0; padding-left: var(--jf-space-2); display: grid; gap: 2px; font-size: var(--jf-text-sm); }
.yes { color: var(--jf-color-success); }
.no { color: var(--jf-color-danger); }
.buttons { display: flex; flex-wrap: wrap; gap: var(--jf-space-1); }
.spacer { flex: 1; }
</style>

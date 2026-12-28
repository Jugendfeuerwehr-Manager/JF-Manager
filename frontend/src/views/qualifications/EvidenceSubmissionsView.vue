<template>
  <AppPage>
    <OverviewHeader eyebrow="Qualifikationen" title="Eingereichte Nachweise" subtitle="Erst deine Prüfung macht aus einem Foto einen gültigen Nachweis.">
      <template #actions><Button label="Zur Übersicht" icon="pi pi-angle-left" severity="secondary" outlined @click="router.push({ name: 'qualifications' })" /></template>
    </OverviewHeader>
    <StateView v-if="store.loading" kind="loading" />
    <StateView v-else-if="store.loadError" :kind="stateForError(store.loadError)" @retry="store.fetchSubmissions()" />
    <StateView v-else-if="!store.submissions.length" kind="empty" title="Nichts zu prüfen" message="Wenn jemand einen Nachweis fotografiert, erscheint er hier." />
    <ul v-else class="list">
      <li v-for="row in store.submissions" :key="row.id" class="card">
        <div>
          <h2>{{ row.type_name }}</h2>
          <p>{{ row.name }}<span class="muted">, {{ row.departments.join(', ') }}</span></p>
          <p class="muted">Eingereicht am {{ formatDay(row.submitted_at) }}</p>
        </div>
        <Button :label="row.is_pdf ? 'PDF öffnen' : 'Foto öffnen'" icon="pi pi-image" severity="secondary" outlined @click="openFile(row.id)" />
        <label class="field">Erworben am<InputText v-model="dates[row.id]" type="date" :max="today" /></label>
        <label v-if="rejecting === row.id" class="field">Warum passt es nicht?<InputText v-model="reason" maxlength="300" placeholder="z. B. Datum nicht lesbar" /></label>
        <p v-if="store.error && last === row.id" class="late" role="alert">{{ store.error }}</p>
        <div class="actions">
          <Button :label="rejecting === row.id ? 'Mit Begründung ablehnen' : 'Ablehnen'" severity="danger" outlined :disabled="rejecting === row.id && !reason.trim()" @click="reject(row.id)" />
          <Button label="Übernehmen" icon="pi pi-check" :disabled="!dates[row.id]" :loading="store.busy && last === row.id" @click="accept(row.id)" />
        </div>
      </li>
    </ul>
    <AppDialog v-model:visible="viewer" header="Nachweis" :style="{ width: 'min(60rem, 96vw)' }" @hide="release">
      <iframe v-if="file?.type === 'application/pdf'" :src="url" title="Eingereichter Nachweis" class="pdf"></iframe>
      <img v-else-if="url" :src="url" alt="Eingereichter Nachweis" class="photo" />
    </AppDialog>
  </AppPage>
</template>

<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import Button from 'primevue/button'
import AppDialog from '@/components/common/AppDialog.vue'
import InputText from 'primevue/inputtext'
import { useToast } from 'primevue/usetoast'
import StateView, { stateForError } from '@/components/common/StateView.vue'
import AppPage from '@/components/layout/AppPage.vue'
import OverviewHeader from '@/components/layout/OverviewHeader.vue'
import { useReadinessStore } from '@/stores/readiness'
import { toIsoDate } from '@/utils/calendarLayout'
import { formatDay } from '@/utils/equipmentDue'

const store = useReadinessStore()
const router = useRouter()
const toast = useToast()
const today = toIsoDate(new Date())
const dates = ref<Record<number, string>>({})
const rejecting = ref<number | null>(null)
const reason = ref('')
const last = ref<number | null>(null)
const viewer = ref(false)
const file = ref<Blob | null>(null)
const url = ref('')

watch(() => store.submissions, (rows) => { for (const row of rows) dates.value[row.id] ??= row.date_acquired }, { immediate: true })

async function openFile(id: number) {
  last.value = id
  file.value = await store.submissionFile(id)
  if (!file.value) return
  url.value = URL.createObjectURL(file.value)
  viewer.value = true
}
function release() {
  if (url.value) URL.revokeObjectURL(url.value)
  url.value = ''
}
async function accept(id: number) {
  last.value = id
  if (await store.decide(id, { accept: true, date_acquired: dates.value[id] })) toast.add({ severity: 'success', summary: 'Nachweis übernommen', life: 3000 })
}
async function reject(id: number) {
  last.value = id
  if (rejecting.value !== id) {
    rejecting.value = id
    reason.value = ''
    return
  }
  if (await store.decide(id, { accept: false, reason: reason.value })) toast.add({ severity: 'info', summary: 'Abgelehnt, die Person bekommt Bescheid', life: 3000 })
}
onMounted(store.fetchSubmissions)
onBeforeUnmount(release)
</script>

<style scoped>
.list { list-style: none; margin: 0; padding: 0; display: grid; grid-template-columns: repeat(auto-fill, minmax(min(22rem, 100%), 1fr)); gap: var(--jf-space-2); }
.card { display: grid; gap: var(--jf-space-1-5); align-content: start; padding: 1.25rem; border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-lg); background: var(--jf-color-card); }
h2, p { margin: 0; }
h2 { font-size: var(--jf-text-lg); }
.muted { color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); }
.field { display: grid; gap: var(--jf-space-0-5); font-size: var(--jf-text-sm); font-weight: var(--jf-weight-semibold); }
.late { color: var(--jf-color-danger); font-size: var(--jf-text-sm); }
.actions { display: flex; flex-wrap: wrap; gap: var(--jf-space-1); }
.actions > * { flex: 1; }
.pdf { width: 100%; height: 75vh; border: 0; }
.photo { display: block; max-width: 100%; max-height: 75vh; margin: 0 auto; }
</style>

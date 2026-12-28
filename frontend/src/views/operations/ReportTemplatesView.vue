<template>
  <div class="templates-page">
    <OperationsAreaHeader active="templates">
      <template v-if="owners.length" #actions><Button label="Neue Vorlage" icon="pi pi-plus" @click="openDialog" /></template>
    </OperationsAreaHeader>
    <Message v-if="store.error && !dialog" severity="error" :closable="false">{{ store.error }}</Message>
    <StateView v-if="store.loading && !store.templates.length" kind="loading" />
    <StateView v-else-if="store.loadError" :kind="stateForError(store.loadError)" @retry="store.fetchAll()" />
    <template v-else>
      <section class="card" aria-labelledby="templates-title">
        <div class="row row--between">
          <h2 id="templates-title">Berichtsvorlagen</h2>
          <div v-if="owners.length" class="row">
            <Select v-if="owners.length > 1" v-model="owner" :options="owners" option-label="name" option-value="key" aria-label="Standardvorlagen für" />
            <Button label="Standardvorlagen anlegen" severity="secondary" outlined :loading="store.busy" @click="install" />
          </div>
        </div>
        <p class="muted">Der JF Manager wählt die Vorlage nach dem Alarmstichwort. Passt keine, kommt die allgemeine. Vorlagen der Abteilung gehen denen der Organisation vor.</p>
        <p v-if="!store.templates.length">Noch keine eigene Vorlage. Bis dahin erscheinen in jedem Bericht die allgemeinen Fragen.</p>
        <ul v-else class="lines">
          <li v-for="template in store.templates" :key="template.id">
            <router-link :to="{ name: 'report-template', params: { id: String(template.id) } }" class="template">
              <strong>{{ template.name }}</strong>
              <span class="muted">{{ [KINDS[template.kind], ownerName(template.department), template.keywords.join(', ')].filter(Boolean).join(' · ') }}</span>
            </router-link>
            <StatusBadge v-if="!template.version" label="Entwurf" severity="warning" />
            <StatusBadge v-else-if="template.has_changes" :label="`Version ${template.version}, geändert`" severity="info" />
            <StatusBadge v-else :label="`Version ${template.version}`" severity="success" />
          </li>
        </ul>
      </section>
      <TextBlocksCard :owners="owners" />
    </template>

    <AppDialog kind="short" v-model:visible="dialog" header="Neue Vorlage" :style="{ width: 'min(28rem, 96vw)' }">
      <form class="form" @submit.prevent="create">
        <label class="field">Bericht<Select v-model="form.kind" :options="kindOptions" option-label="label" option-value="value" /></label>
        <label class="field">Name (Einsatzart)<InputText v-model="form.name" maxlength="30" required /></label>
        <label v-if="owners.length > 1" class="field">Gilt für<Select v-model="owner" :options="owners" option-label="name" option-value="key" /></label>
        <Message v-if="store.error" severity="error" :closable="false">{{ store.error }}</Message>
        <Button type="submit" label="Anlegen" :loading="store.busy" />
      </form>
    </AppDialog>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import Button from 'primevue/button'
import AppDialog from '@/components/common/AppDialog.vue'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import Select from 'primevue/select'
import { useToast } from 'primevue/usetoast'
import StateView, { stateForError } from '@/components/common/StateView.vue'
import StatusBadge from '@/components/common/StatusBadge.vue'
import OperationsAreaHeader from '@/components/operations/organisms/OperationsAreaHeader.vue'
import TextBlocksCard from '@/components/operations/organisms/TextBlocksCard.vue'
import { useReportTemplatesStore } from '@/stores/reportTemplates'
import type { ReportKind } from '@/types/operations'

const KINDS: Record<ReportKind, string> = { total: 'Gesamtbericht', vehicle: 'Fahrzeugbericht' }
const kindOptions = (Object.keys(KINDS) as ReportKind[]).map((value) => ({ value, label: KINDS[value] }))
const router = useRouter()
const toast = useToast()
const store = useReportTemplatesStore()
const dialog = ref(false)
const form = reactive<{ kind: ReportKind; name: string }>({ kind: 'total', name: '' })
// "0" stands for the organisation: a select cannot tell `null` from "nothing chosen"
const owner = ref(0)
const owners = computed(() => [
  ...store.options.departments.map((department) => ({ id: department.id as number | null, key: department.id, name: department.name })),
  ...(store.options.organization ? [{ id: null, key: 0, name: 'Alle Abteilungen (Organisation)' }] : []),
])
const ownerId = computed(() => owners.value.find((entry) => entry.key === owner.value)?.id ?? null)
watch(owners, (list) => { if (!list.some((entry) => entry.key === owner.value)) owner.value = list[0]?.key ?? 0 }, { immediate: true })

const ownerName = (id: number | null) => (id === null ? 'Organisation' : (store.options.departments.find((department) => department.id === id)?.name ?? 'andere Abteilung'))
function openDialog() {
  store.error = null
  Object.assign(form, { kind: 'total', name: '' })
  dialog.value = true
}
async function create() {
  const template = await store.create({ ...form, department: ownerId.value, keywords: [], draft: { elements: [] } })
  if (template) await router.push({ name: 'report-template', params: { id: String(template.id) } })
}
async function install() {
  const created = await store.installDefaults(ownerId.value)
  if (created !== null) toast.add({ severity: 'success', summary: created ? `${created} Vorlagen angelegt` : 'Alle Standardvorlagen sind schon da', life: 3000 })
}
onMounted(() => store.fetchAll())
</script>

<style scoped src="../../components/operations/organisms/operationCards.css"></style>
<style scoped>
.templates-page { display: grid; grid-template-columns: minmax(0, 1fr); gap: var(--jf-space-2); }
.template { display: grid; gap: 2px; flex: 1; min-width: 0; padding: var(--jf-space-1) 0; color: var(--jf-color-text); text-decoration: none; }
.template:hover strong { text-decoration: underline; }
.template:focus-visible { outline: var(--jf-focus-ring); outline-offset: 2px; }
.form { display: grid; gap: var(--jf-space-1-5); }
</style>

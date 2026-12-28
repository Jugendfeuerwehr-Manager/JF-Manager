<template>
  <AppPage>
    <OverviewHeader
      eyebrow="Feuerwehr" title="Unfall melden" :back-to="back" back-label="Zurück"
      :subtitle="store.options?.source ? store.options.source.title : 'Verletzung aus Einsatz oder Dienst festhalten'"
    />
    <section v-if="sent" class="card done" role="status">
      <h2><i class="pi pi-check-circle" aria-hidden="true"></i> Die Meldung ist angekommen</h2>
      <p>{{ sent.may_view ? 'Du kannst sie jetzt öffnen und weiter bearbeiten.' : 'Die zuständige Person hat eine Aufgabe im Eingang. Du kannst die Meldung aus Datenschutzgründen nicht mehr öffnen.' }}</p>
      <div class="actions">
        <Button v-if="sent.may_view" label="Meldung öffnen" @click="router.push({ name: 'accident', params: { id: String(sent.id) } })" />
        <Button label="Zurück" severity="secondary" outlined @click="router.push(back)" />
      </div>
    </section>
    <StateView v-else-if="store.loading && !store.options" kind="loading" />
    <StateView v-else-if="store.loadError" :kind="stateForError(store.loadError)" @retry="load()" />
    <form v-else-if="store.options" class="layout" @submit.prevent="send">
      <section class="card" aria-labelledby="acc-who">
        <h2 id="acc-who">Wer, wann und wo?</h2>
        <label v-if="store.options.departments.length > 1" class="field" for="acc-department">Abteilung
          <Select v-model="form.department" input-id="acc-department" :options="store.options.departments" option-label="name" option-value="id" @change="changeDepartment" />
        </label>
        <label class="field" for="acc-member">Verletzte Person
          <Select v-model="form.member" input-id="acc-member" :options="store.options.people" option-label="name" option-value="id" filter placeholder="Name wählen" />
        </label>
        <label class="field">Unfallzeit<InputText v-model="form.happened_at" type="datetime-local" required :max="now" /></label>
        <label class="field">Ort<InputText v-model="form.place" maxlength="120" required /></label>
      </section>
      <section class="card" aria-labelledby="acc-what">
        <h2 id="acc-what">Was ist passiert?</h2>
        <label class="field">Hergang<Textarea v-model="form.description" rows="3" maxlength="4000" required auto-resize placeholder="z. B. Auf nasser Treppe ausgerutscht" /></label>
        <label class="field">Verletzung<Textarea v-model="form.injury" rows="2" maxlength="4000" required auto-resize placeholder="z. B. Prellung am linken Knie" /></label>
        <label class="field">Erste Hilfe: was und durch wen?<Textarea v-model="form.first_aid" rows="2" maxlength="4000" auto-resize /></label>
        <div class="field"><span>Ärztliche Behandlung</span><SegmentedControl v-model="form.treatment" label="Ärztliche Behandlung" :options="TREATMENTS" /></div>
        <label class="field">Zeugen<InputText v-model="form.witnesses" maxlength="4000" /></label>
      </section>
      <section class="card foot">
        <p class="muted"><i class="pi pi-lock" aria-hidden="true"></i> Die Angaben werden verschlüsselt gespeichert. Lesen kann sie nur, wer das eigene Recht für Unfallmeldungen hat, und jedes Öffnen wird protokolliert.</p>
        <p v-if="store.error" class="error" role="alert">{{ store.error }}</p>
        <Button type="submit" label="Meldung absenden" icon="pi pi-send" :disabled="!complete" :loading="store.busy" />
      </section>
    </form>
  </AppPage>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import Button from 'primevue/button'
import InputText from 'primevue/inputtext'
import Select from 'primevue/select'
import Textarea from 'primevue/textarea'
import SegmentedControl from '@/components/common/SegmentedControl.vue'
import StateView, { stateForError } from '@/components/common/StateView.vue'
import AppPage from '@/components/layout/AppPage.vue'
import OverviewHeader from '@/components/layout/OverviewHeader.vue'
import { useAccidentsStore } from '@/stores/accidents'
import type { AccidentTreatment } from '@/types/accidents'
import { TREATMENTS, toLocalInput } from '@/utils/accidents'

const route = useRoute()
const router = useRouter()
const store = useAccidentsStore()
const operation = Number(route.query.einsatz) || undefined
const session = Number(route.query.dienst) || undefined
const now = toLocalInput(new Date())
const sent = ref<{ id: number; may_view: boolean } | null>(null)
const form = reactive({
  department: null as number | null, member: null as number | null, happened_at: now, place: '',
  description: '', injury: '', first_aid: '', treatment: 'none' as AccidentTreatment, witnesses: '',
})
const back = computed(() => {
  if (operation) return { name: 'operation-detail', params: { id: String(operation) } }
  if (session) return { name: 'training-planner', params: { id: String(session) } }
  return { name: 'accidents' }
})
const complete = computed(() => Boolean(form.member && form.happened_at && form.place.trim() && form.description.trim() && form.injury.trim()))

async function load(department?: number) {
  await store.fetchOptions({ operation, session, ...(department ? { department } : {}) })
  if (!store.options) return
  form.department = store.options.department
  form.place ||= store.options.source?.place ?? ''
  if (store.options.source?.at && !department) form.happened_at = toLocalInput(store.options.source.at)
}
function changeDepartment() {
  form.member = null
  if (form.department) void load(form.department)
}
async function send() {
  if (!form.member || !form.department) return
  sent.value = await store.submit({ ...form, department: form.department, member: form.member, happened_at: new Date(form.happened_at).toISOString(), operation, session })
}
onMounted(() => {
  store.options = null
  store.error = null
  void load()
})
</script>

<style scoped src="./accidents.css"></style>

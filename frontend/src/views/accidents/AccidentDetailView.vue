<template>
  <AppPage>
    <StateView v-if="store.loading && !row" kind="loading" />
    <StateView v-else-if="store.loadError" :kind="stateForError(store.loadError)" @retry="store.open(id)" />
    <template v-else-if="row">
      <OverviewHeader eyebrow="Unfallmeldung" :title="row.person_name" :back-to="{ name: 'accidents' }" back-label="Unfallmeldungen" :subtitle="[formatTime(row.happened_at), row.place, row.source].filter(Boolean).join(' · ')">
        <template #badge><StatusBadge :label="STATUS_LABEL[row.status]" :severity="STATUS_SEVERITY[row.status]" /></template>
      </OverviewHeader>
      <div class="layout">
        <section class="card" aria-labelledby="acc-steps">
          <h2 id="acc-steps">Nächster Schritt</h2>
          <p v-if="row.status === 'open'" class="muted">Ist jemand mehr als drei Tage arbeitsunfähig, muss der Unfall innerhalb von drei Tagen beim Unfallversicherungsträger angezeigt werden (§ 193 SGB VII).</p>
          <p v-if="row.reported_on">Gemeldet am {{ formatDay(row.reported_on) }}</p>
          <p class="muted">Eingetragen von {{ row.created_by_name || 'einem gelöschten Konto' }} am {{ formatTime(row.created_at) }}</p>
          <p v-if="row.status === 'closed'" class="muted">Abgeschlossene Meldungen löscht der JF Manager nach der Aufbewahrungsfrist von fünf Jahren.</p>
          <div v-if="row.may_change" class="actions">
            <Button v-if="row.status === 'open'" label="Als gemeldet eintragen" icon="pi pi-send" :loading="store.busy" @click="store.update(row.id, { status: 'reported' })" />
            <Button v-if="row.status !== 'closed'" label="Abschließen" icon="pi pi-check" severity="secondary" outlined :disabled="store.busy" @click="store.update(row.id, { status: 'closed' })" />
            <Button v-else label="Wieder öffnen" severity="secondary" outlined :disabled="store.busy" @click="store.update(row.id, { status: 'open' })" />
          </div>
          <p v-if="store.error" class="error" role="alert">{{ store.error }}</p>
        </section>
        <section class="card" aria-labelledby="acc-details">
          <h2 id="acc-details">Angaben</h2>
          <form v-if="editing" class="card__form" @submit.prevent="save">
            <label v-for="field in FIELDS" :key="field.key" class="field">{{ field.label }}<Textarea v-model="texts[field.key]" rows="2" maxlength="4000" auto-resize :required="field.required" /></label>
            <div class="field"><span>Ärztliche Behandlung</span><SegmentedControl v-model="treatment" label="Ärztliche Behandlung" :options="TREATMENTS" /></div>
            <div class="actions">
              <Button type="submit" label="Speichern" :loading="store.busy" />
              <Button label="Abbrechen" severity="secondary" text @click="editing = false" />
            </div>
          </form>
          <template v-else>
            <dl class="facts">
              <div v-for="field in FIELDS" :key="field.key"><dt>{{ field.label }}</dt><dd>{{ row[field.key] || 'Keine Angabe' }}</dd></div>
              <div><dt>Ärztliche Behandlung</dt><dd>{{ TREATMENTS.find((entry) => entry.value === row?.treatment)?.label }}</dd></div>
            </dl>
            <Button v-if="row.may_change && row.status !== 'closed'" class="edit" label="Bearbeiten" icon="pi pi-pencil" severity="secondary" outlined @click="edit" />
          </template>
        </section>
      </div>
    </template>
  </AppPage>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, reactive, ref } from 'vue'
import { useRoute } from 'vue-router'
import Button from 'primevue/button'
import Textarea from 'primevue/textarea'
import { formatTime } from '@/api/operations'
import SegmentedControl from '@/components/common/SegmentedControl.vue'
import StateView, { stateForError } from '@/components/common/StateView.vue'
import StatusBadge from '@/components/common/StatusBadge.vue'
import AppPage from '@/components/layout/AppPage.vue'
import OverviewHeader from '@/components/layout/OverviewHeader.vue'
import { useAccidentsStore } from '@/stores/accidents'
import type { AccidentTreatment } from '@/types/accidents'
import { STATUS_LABEL, STATUS_SEVERITY, TREATMENTS } from '@/utils/accidents'
import { formatDay } from '@/utils/equipmentDue'

const FIELDS = [
  { key: 'description', label: 'Hergang', required: true },
  { key: 'injury', label: 'Verletzung', required: true },
  { key: 'first_aid', label: 'Erste Hilfe', required: false },
  { key: 'witnesses', label: 'Zeugen', required: false },
] as const

const store = useAccidentsStore()
const id = Number(useRoute().params.id)
const row = computed(() => store.current)
const editing = ref(false)
const texts = reactive({ description: '', injury: '', first_aid: '', witnesses: '' })
const treatment = ref<AccidentTreatment>('none')

function edit() {
  if (!row.value) return
  for (const { key } of FIELDS) texts[key] = row.value[key]
  treatment.value = row.value.treatment
  editing.value = true
}
async function save() {
  if (await store.update(id, { ...texts, treatment: treatment.value })) editing.value = false
}
onMounted(() => {
  store.error = null
  void store.open(id)
})
onBeforeUnmount(store.forget)
</script>

<style scoped src="./accidents.css"></style>
<style scoped>
.card__form { display: grid; gap: var(--jf-space-1-5); }
.facts { display: grid; gap: var(--jf-space-1-5); margin: 0; }
.facts dt { color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); }
.facts dd { margin: 0; white-space: pre-wrap; overflow-wrap: anywhere; }
.edit { justify-self: start; }
</style>

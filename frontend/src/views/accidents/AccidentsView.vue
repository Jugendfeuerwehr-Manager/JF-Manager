<template>
  <AppPage>
    <OverviewHeader eyebrow="Feuerwehr" title="Unfallmeldungen" subtitle="Verletzungen aus Einsatz und Dienst">
      <template #actions><Button v-if="mayAdd" label="Unfall melden" icon="pi pi-plus" @click="router.push({ name: 'accident-new' })" /></template>
    </OverviewHeader>
    <template v-if="mayView">
      <SegmentedControl v-model="show" label="Anzeigen" class="switch" :options="[{ value: 'open', label: 'Offen' }, { value: 'all', label: 'Alle' }]" />
      <StateView v-if="store.loading && !store.rows.length" kind="loading" />
      <StateView v-else-if="store.loadError" :kind="stateForError(store.loadError)" @retry="load" />
      <StateView v-else-if="!store.rows.length" kind="empty" :title="show === 'open' ? 'Nichts offen' : 'Noch keine Meldung'" message="Neue Meldungen erscheinen hier und als Aufgabe im Eingang." />
      <template v-else>
        <ul class="rows">
          <li v-for="row in store.rows" :key="row.id">
            <router-link :to="{ name: 'accident', params: { id: String(row.id) } }" class="row">
              <span class="row__text"><strong>{{ row.person_name }}</strong><span class="muted">{{ [formatTime(row.happened_at), row.place, row.source, row.department_name].filter(Boolean).join(' · ') }}</span></span>
              <StatusBadge :label="STATUS_LABEL[row.status]" :severity="STATUS_SEVERITY[row.status]" />
            </router-link>
          </li>
        </ul>
        <Button v-if="store.rows.length < store.total" label="Weitere laden" severity="secondary" outlined :loading="store.loading" @click="store.fetchList(show === 'open', true)" />
      </template>
    </template>
    <StateView v-else kind="empty" title="Du kannst hier Unfälle melden" message="Lesen darf die Meldungen nur, wer das eigene Recht dafür hat." />
  </AppPage>
</template>

<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import Button from 'primevue/button'
import { formatTime } from '@/api/operations'
import SegmentedControl from '@/components/common/SegmentedControl.vue'
import StateView, { stateForError } from '@/components/common/StateView.vue'
import StatusBadge from '@/components/common/StatusBadge.vue'
import AppPage from '@/components/layout/AppPage.vue'
import OverviewHeader from '@/components/layout/OverviewHeader.vue'
import { useAccidentsStore } from '@/stores/accidents'
import { useAuthStore } from '@/stores/auth'
import { STATUS_LABEL, STATUS_SEVERITY } from '@/utils/accidents'

const router = useRouter()
const store = useAccidentsStore()
const auth = useAuthStore()
const mayView = computed(() => auth.hasPerm('accidents.view_accidentreport'))
const mayAdd = computed(() => auth.hasPerm('accidents.add_accidentreport'))
const show = ref<'open' | 'all'>('open')

async function load() {
  if (mayView.value) await store.fetchList(show.value === 'open')
}
watch(show, load)
onMounted(load)
</script>

<style scoped src="./accidents.css"></style>
<style scoped>
.switch { max-width: 20rem; }
.rows { list-style: none; margin: var(--jf-space-2) 0; padding: 0; display: grid; gap: var(--jf-space-1); }
.row { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: var(--jf-space-1); min-height: 3.5rem; padding: var(--jf-space-1-5) var(--jf-space-2); border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-lg); background: var(--jf-color-card); color: var(--jf-color-text); text-decoration: none; }
.row:hover { background: var(--surface-hover); }
.row:focus-visible { outline: var(--jf-focus-ring); outline-offset: 2px; }
.row__text { display: grid; gap: 2px; flex: 1 1 16rem; }
</style>

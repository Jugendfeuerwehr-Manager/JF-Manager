<template>
  <div class="counts">
    <OverviewHeader title="Inventur" subtitle="Bestand zählen und Abweichungen buchen">
      <template #actions>
        <Button v-if="canStart" label="Inventur starten" icon="pi pi-plus" @click="openCreate" />
      </template>
    </OverviewHeader>

    <Message v-if="store.error" severity="error" :closable="true" @close="store.error = null">{{ store.error }}</Message>

    <p v-if="!store.loading && !store.counts.length" class="empty">
      Noch keine Inventur. {{ canStart ? 'Starte eine, um den Bestand der Abteilung zu zählen.' : 'Sobald die Inventarverwaltung eine startet, kannst du hier mitzählen.' }}
    </p>

    <ul class="count-list">
      <li v-for="count in store.counts" :key="count.id">
        <RouterLink :to="{ name: 'stocktaking-overview', params: { id: count.id } }" class="count-list__link">
          <span class="count-list__text">
            <strong>{{ count.title }}</strong>
            <small>{{ count.department_name ?? 'Zentrales Lager' }} · gestartet {{ formatDate(count.created_at) }}{{ count.created_by_name ? ` von ${count.created_by_name}` : '' }}</small>
          </span>
          <span class="status" :class="`status--${count.status}`">{{ statusLabel[count.status] }}</span>
          <i class="pi pi-chevron-right" aria-hidden="true"></i>
        </RouterLink>
      </li>
    </ul>

    <Dialog v-model:visible="createOpen" modal header="Inventur starten" :style="{ width: 'min(34rem, 96vw)' }">
      <form class="create" @submit.prevent="create">
        <label class="field">
          <span>Titel</span>
          <InputText v-model="form.title" required maxlength="200" />
        </label>
        <label class="field">
          <span>Abteilung</span>
          <Select v-model="form.department" :options="departmentOptions" option-label="label" option-value="value" placeholder="Abteilung wählen" @change="loadLocations" />
        </label>
        <div class="field">
          <span>Lagerorte</span>
          <p v-if="!store.locations.length" class="muted">Für diese Abteilung gibt es keinen Lagerort. Lege zuerst einen unter Inventar › Lagerorte an.</p>
          <template v-else>
            <label class="check">
              <Checkbox v-model="form.all" binary input-id="all-locations" />
              <span>Alle {{ store.locations.length }} Lagerorte zählen</span>
            </label>
            <MultiSelect
              v-if="!form.all"
              v-model="form.locations"
              :options="store.locations"
              option-label="full_path"
              option-value="id"
              placeholder="Lagerorte wählen"
              display="chip"
              filter
            />
            <small class="muted">Persönliche Lagerorte von Mitgliedern werden nie gezählt. Unterorte gewählter Lagerorte zählen mit.</small>
          </template>
        </div>
        <label class="check">
          <Checkbox v-model="form.blind" binary input-id="blind" />
          <span>
            <strong>Blindzählung</strong> (empfohlen)<br />
            <small class="muted">Die Soll-Menge sieht man erst nach dem Zählen eines Lagerorts oder Artikels. So wird gezählt statt nur bestätigt.</small>
          </span>
        </label>
        <div class="actions">
          <Button type="button" label="Abbrechen" severity="secondary" text @click="createOpen = false" />
          <Button type="submit" label="Starten" icon="pi pi-play" :loading="store.saving" :disabled="!canSubmit" />
        </div>
      </form>
    </Dialog>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { RouterLink, useRouter } from 'vue-router'
import Button from 'primevue/button'
import Checkbox from 'primevue/checkbox'
import Dialog from 'primevue/dialog'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import MultiSelect from 'primevue/multiselect'
import Select from 'primevue/select'
import OverviewHeader from '@/components/layout/OverviewHeader.vue'
import { useStocktakingStore } from '@/stores/stocktaking'
import { useAuthStore } from '@/stores/auth'
import { useDepartmentsStore } from '@/stores/departments'
import type { StockCountStatus } from '@/types/stocktaking'

const store = useStocktakingStore()
const auth = useAuthStore()
const departments = useDepartmentsStore()
const router = useRouter()

const canStart = computed(() => auth.hasPerm('stocktaking.book_stockcount'))
const statusLabel: Record<StockCountStatus, string> = { open: 'Läuft', booked: 'Gebucht', cancelled: 'Abgebrochen' }
const departmentOptions = computed(() => departments.departments.map(d => ({ value: d.id, label: d.name })))

const createOpen = ref(false)
const form = reactive({ title: '', department: null as number | null, all: true, locations: [] as number[], blind: true })
const canSubmit = computed(() => Boolean(form.title.trim()) && store.locations.length > 0 && (form.all || form.locations.length > 0))

function formatDate(value: string) {
  return new Date(value).toLocaleDateString('de-DE')
}

async function loadLocations() {
  form.locations = []
  await store.loadLocations(form.department)
}

async function openCreate() {
  const month = new Date().toLocaleDateString('de-DE', { month: 'long', year: 'numeric' })
  form.title = `Inventur ${month}`
  form.department = departments.activeDepartmentId ?? departments.departments[0]?.id ?? null
  form.all = true
  form.blind = true
  createOpen.value = true
  await loadLocations()
}

async function create() {
  const created = await store.createCount({
    title: form.title.trim(),
    department: form.department,
    blind: form.blind,
    location_ids: form.all ? [] : form.locations,
  })
  if (!created) return
  createOpen.value = false
  await router.push({ name: 'stocktaking-overview', params: { id: created.id } })
}

onMounted(() => void store.fetchCounts())
</script>

<style scoped>
.counts { display: flex; flex-direction: column; gap: var(--jf-space-2); max-width: 56rem; }
.empty { color: var(--jf-color-text-muted); }
.count-list { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: var(--jf-space-1); }
.count-list__link {
  display: flex;
  align-items: center;
  gap: var(--jf-space-1-5);
  padding: var(--jf-space-1-5) var(--jf-space-2);
  background: var(--jf-color-card);
  border: 1px solid var(--jf-color-border);
  border-radius: var(--jf-radius-lg);
  color: var(--jf-color-text);
  text-decoration: none;
  min-height: var(--jf-touch-target);
}
.count-list__text { flex: 1; display: flex; flex-direction: column; }
.count-list__text small { color: var(--jf-color-text-muted); }
.status { font-size: var(--jf-text-xs); font-weight: var(--jf-weight-semibold); border-radius: 999px; padding: 0.2rem 0.6rem; }
.status--open { background: var(--jf-color-info-surface); color: var(--jf-color-info); }
.status--booked { background: var(--jf-color-success-surface); color: var(--jf-color-success); }
.status--cancelled { background: var(--p-content-hover-background); color: var(--jf-color-text-muted); }
.create { display: flex; flex-direction: column; gap: var(--jf-space-2); }
.field { display: flex; flex-direction: column; gap: var(--jf-space-0-5); }
.field > span { font-weight: var(--jf-weight-semibold); font-size: var(--jf-text-sm); }
.check { display: flex; align-items: flex-start; gap: var(--jf-space-1); }
.muted { color: var(--jf-color-text-muted); margin: 0; }
.actions { display: flex; justify-content: flex-end; gap: var(--jf-space-1); }
</style>

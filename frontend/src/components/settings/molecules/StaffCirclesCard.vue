<template>
  <SettingsCategoryCard
    v-if="departments.length"
    title="Personenkreise"
    description="Wer wird bei einem Dienst um Zu- oder Absage gebeten? Personenkreise vergeben keine Rechte."
    icon="pi pi-users"
  >
    <div class="circles">
      <div class="part-field circles__scope">
        <label for="circles-department">Abteilung</label>
        <select id="circles-department" v-model="department" class="part-input">
          <option v-for="row in departments" :key="row.id" :value="row.id">{{ row.name }}</option>
        </select>
      </div>
      <StateView v-if="!choices && !store.choicesError" kind="loading" />
      <StateView v-else-if="!choices" kind="error" :message="store.choicesError ?? undefined" @retry="load(true)" />
      <template v-else>
        <p v-if="!hasDefault" class="part-hint">
          <strong>Standardkreis „Betreuende“: {{ people(choices.default_member_ids.length) }}.</strong>
          Das sind alle, deren Rolle in der Abteilung die Anwesenheit im Dienstbuch bearbeiten darf. Ein eigener Kreis kann ihn als Standard ablösen.
        </p>
        <ul v-if="choices.circles.length" class="circles__list">
          <li v-for="circle in choices.circles" :key="circle.id">
            <span class="circles__name">{{ circle.name }}</span>
            <StatusBadge v-if="circle.is_default" label="Standard" severity="info" icon="pi pi-star" />
            <StatusBadge v-if="circle.archived" label="Archiviert" severity="neutral" icon="pi pi-inbox" />
            <span class="part-hint">{{ people(circle.member_ids.length) }}</span>
            <span class="circles__actions">
              <Button v-if="!circle.archived" label="Bearbeiten" icon="pi pi-pencil" size="small" severity="secondary" text :aria-label="`${circle.name} bearbeiten`" @click="edit(circle)" />
              <Button :label="circle.archived ? 'Wiederherstellen' : 'Archivieren'" size="small" severity="secondary" text :aria-label="`${circle.name} ${circle.archived ? 'wiederherstellen' : 'archivieren'}`" :disabled="store.saving" @click="archive(circle)" />
            </span>
          </li>
        </ul>
        <p v-if="store.saveError && !open && touched" class="part-error" role="alert"><i class="pi pi-exclamation-circle" aria-hidden="true"></i>{{ store.saveError }}</p>
        <div><Button label="Personenkreis anlegen" icon="pi pi-plus" severity="secondary" outlined @click="edit(null)" /></div>
      </template>
    </div>

    <AppDialog v-model:visible="open" :header="editing ? 'Personenkreis bearbeiten' : 'Personenkreis anlegen'" :style="{ width: '34rem', maxWidth: 'calc(100vw - 24px)' }">
      <form v-if="choices" id="circle-form" class="circles__form" @submit.prevent="save">
        <div class="part-field"><label for="circle-name">Name</label><input id="circle-name" v-model="form.name" class="part-input" maxlength="80" required placeholder="z. B. Führung"></div>
        <div class="part-field">
          <label for="circle-roles">Rollen</label>
          <MultiSelect v-model="form.roles" input-id="circle-roles" :options="choices.roles" option-label="name" option-value="id" display="chip" placeholder="Keine" />
          <span class="part-hint">Wer die Rolle in dieser Abteilung hat, gehört automatisch dazu.</span>
        </div>
        <div class="part-field">
          <label for="circle-users">Einzelne Personen</label>
          <MultiSelect v-model="form.users" input-id="circle-users" :options="choices.people" option-label="name" option-value="id" filter display="chip" placeholder="Keine" />
        </div>
        <label class="part-check"><input v-model="form.is_default" type="checkbox">Standardkreis dieser Abteilung</label>
        <p class="part-hint">Der Standardkreis gilt für alle Dienste ohne eigene Auswahl.</p>
        <p v-if="store.saveError && touched" class="part-error" role="alert"><i class="pi pi-exclamation-circle" aria-hidden="true"></i>{{ store.saveError }}</p>
      </form>
      <template #footer>
        <Button label="Abbrechen" severity="secondary" text @click="open = false" />
        <Button label="Speichern" type="submit" form="circle-form" :loading="store.saving" />
      </template>
    </AppDialog>
  </SettingsCategoryCard>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import Button from 'primevue/button'
import AppDialog from '@/components/common/AppDialog.vue'
import MultiSelect from 'primevue/multiselect'
import StateView from '@/components/common/StateView.vue'
import StatusBadge from '@/components/common/StatusBadge.vue'
import SettingsCategoryCard from '../atoms/SettingsCategoryCard.vue'
import { useDepartmentsStore } from '@/stores/departments'
import { useStaffAudienceStore } from '@/stores/staffAudience'
import type { StaffCircle, StaffCircleInput } from '@/types/staffAudience'

/** The overview of the defaults names the departments the account plans; the card beside loads it. */
const store = useStaffAudienceStore()
const departments = computed(() => store.defaults?.departments ?? [])
const department = ref<number | null>(null)
const choices = computed(() => (department.value === null ? null : store.choices[department.value] ?? null))
const hasDefault = computed(() => choices.value?.circles.some(circle => circle.is_default && circle.member_ids.length) ?? false)
const people = (count: number) => (count === 1 ? '1 Person' : `${count} Personen`)

watch(departments, (rows) => {
  if (department.value !== null || !rows.length) return
  const active = useDepartmentsStore().activeDepartmentId
  department.value = rows.find(row => row.id === active)?.id ?? rows[0]!.id
}, { immediate: true })
function load(force = false) {
  if (department.value !== null) void store.fetchChoices(department.value, force)
}
watch(department, () => load(true), { immediate: true })

const open = ref(false)
const touched = ref(false)
const editing = ref<StaffCircle | null>(null)
const form = ref<StaffCircleInput>({ name: '', users: [], roles: [], is_default: false })

function valuesOf(circle: StaffCircle): StaffCircleInput {
  const known = new Set(choices.value?.people.map(person => person.id))
  // Accounts that left the department are dropped, the server would refuse them.
  return { name: circle.name, users: circle.users.filter(id => known.has(id)), roles: [...circle.roles], is_default: circle.is_default }
}
function edit(circle: StaffCircle | null) {
  editing.value = circle
  form.value = circle ? valuesOf(circle) : { name: '', users: [], roles: [], is_default: false }
  touched.value = false
  open.value = true
}
async function save() {
  if (department.value === null) return
  touched.value = true
  if (await store.saveCircle(department.value, form.value, editing.value)) open.value = false
}
async function archive(circle: StaffCircle) {
  if (department.value === null) return
  touched.value = true
  await store.saveCircle(department.value, valuesOf(circle), circle, !circle.archived)
}
</script>

<style scoped src="../../participation/participationCards.css"></style>
<style scoped>
.circles, .circles__form { display: grid; gap: var(--jf-space-2); }
.circles__scope { max-width: 26rem; }
.circles__list { margin: 0; padding: 0; list-style: none; }
.circles__list li { display: flex; flex-wrap: wrap; align-items: center; gap: var(--jf-space-0-5) var(--jf-space-1-5); padding: var(--jf-space-1) 0; border-top: 1px solid var(--jf-color-border); }
.circles__name { font-weight: var(--jf-weight-semibold); overflow-wrap: anywhere; }
.circles__actions { display: flex; margin-left: auto; }
.circles__form :deep(.p-multiselect) { min-width: 0; min-height: var(--jf-touch-target); }
.circles__form :deep(.p-multiselect-label) { flex-wrap: wrap; }
</style>

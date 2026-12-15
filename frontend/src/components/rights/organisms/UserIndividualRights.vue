<template>
  <section class="rights-card" aria-labelledby="individual-heading">
    <header class="card-head">
      <div>
        <h3 id="individual-heading">Einzelrechte</h3>
        <p>Für Ausnahmen, die keine Rolle abdeckt. Jedes Einzelrecht sagt, was es erlaubt und wo es gilt.</p>
      </div>
      <Button v-if="editable" label="Einzelrechte bearbeiten" icon="pi pi-pencil" severity="secondary" outlined @click="openEditor()" />
    </header>

    <p v-if="!entries.length" class="muted">{{ personName }} hat keine Einzelrechte.</p>
    <ul v-else class="entries">
      <li v-for="entry in entries" :key="`${entry.area}:${entry.name}`" :class="{ sensitive: entry.sensitive }">
        <div>
          <strong>{{ entry.title }}</strong>
          <span class="where"> · {{ entry.where }}</span>
          <span v-if="entry.sensitive" class="sensitive-tag">sensibel</span>
          <small>{{ entry.allows }}</small>
        </div>
        <Button
          v-if="editable"
          label="Entfernen"
          severity="secondary"
          outlined
          size="small"
          :disabled="store.saving"
          :aria-label="`${entry.title} ${entry.where} entfernen`"
          @click="remove(entry.area, entry.name)"
        />
      </li>
    </ul>

    <Dialog v-model:visible="editorOpen" modal header="Einzelrechte bearbeiten" :style="{ width: 'min(72rem, 96vw)' }">
      <div class="editor">
        <label for="individual-scope" class="field-label">Gilt</label>
        <select id="individual-scope" v-model="scopeKey" class="scope-select" :disabled="store.saving">
          <option value="org">In der ganzen Organisation – in jeder Abteilung, der {{ personName }} angehört</option>
          <option v-for="department in departments" :key="department.id" :value="String(department.id)">Nur in {{ department.name }}</option>
        </select>
        <div class="editor-layout">
          <PermissionMatrix
            v-model:selected="draft"
            class="matrix"
            :areas="catalog.catalog?.areas ?? []"
            :index="catalog.index"
            :saved="savedForScope"
            :focus="focus"
            :hidden="scopeKey === 'org' ? [] : ORGANIZATION_ONLY"
            id-prefix="individual"
            :initially-open="['members']"
            @focus="focus = $event"
          />
          <PermissionExplanation
            class="explain"
            :entry="focus ? catalog.index.get(focus) ?? null : null"
            :index="catalog.index"
            :granted="focus ? draft.includes(focus) : null"
            :scope="scopeText"
            kicker="Einzelrecht"
            granted-text="Wird vergeben"
            not-granted-text="Wird nicht vergeben"
          />
        </div>
        <Message v-if="store.error" severity="error" :closable="false">{{ store.error }}</Message>
      </div>
      <template #footer>
        <span class="summary">{{ summary }}</span>
        <Button label="Abbrechen" severity="secondary" outlined :disabled="store.saving" @click="editorOpen = false" />
        <Button label="Speichern" icon="pi pi-check" :loading="store.saving" :disabled="!dirty" @click="saveDraft" />
      </template>
    </Dialog>
  </section>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import Button from 'primevue/button'
import Dialog from 'primevue/dialog'
import Message from 'primevue/message'
import { useToast } from 'primevue/usetoast'
import PermissionExplanation from '@/components/rights/molecules/PermissionExplanation.vue'
import PermissionMatrix from '@/components/rights/molecules/PermissionMatrix.vue'
import { usePermissionCatalogStore } from '@/stores/permissionCatalog'
import { useUserRightsStore } from '@/stores/userRights'
import { diffRights } from '@/utils/permissionMatrix'

interface Props {
  personName: string
  readonly?: boolean
}

const props = withDefaults(defineProps<Props>(), { readonly: false })
const store = useUserRightsStore()
const catalog = usePermissionCatalogStore()
const toast = useToast()

const ORGANIZATION_ONLY = ['departments.can_access_all_departments', 'departments.can_manage_all_departments']

const editable = computed(() => !props.readonly && Boolean(store.options?.individual_allowed) && store.individual !== null)
const departments = computed(() => store.columns.filter(column => column.departmentId !== null).map(column => ({ id: column.departmentId!, name: column.name })))
const departmentName = (id: string) => departments.value.find(entry => String(entry.id) === id)?.name ?? 'einer Abteilung'

interface Entry { area: string; name: string; title: string; where: string; allows: string; sensitive: boolean }

/** Individual rights from the editable state, or read-only from the role explanation. */
const entries = computed<Entry[]>(() => {
  const areas: Record<string, string[]> = {}
  if (store.individual) {
    areas.org = store.individual.organization
    Object.assign(areas, store.individual.departments)
  } else {
    for (const row of store.roles) {
      if (row.kind !== 'individual') continue
      areas[row.department_id === null ? 'org' : String(row.department_id)] = row.permissions
    }
  }
  return Object.entries(areas).flatMap(([area, names]) => names.map(name => {
    const known = catalog.index.get(name)
    return {
      area,
      name,
      title: catalog.title(name),
      where: area === 'org' ? 'in der ganzen Organisation' : `nur in ${departmentName(area)}`,
      allows: known?.right.allows ?? '',
      sensitive: Boolean(known?.right.sensitive),
    }
  }))
})

const editorOpen = ref(false)
const scopeKey = ref('org')
const draft = ref<string[]>([])
const focus = ref<string | null>(null)

const savedForScope = computed(() => {
  if (!store.individual) return []
  return scopeKey.value === 'org' ? store.individual.organization : store.individual.departments[scopeKey.value] ?? []
})
const scopeText = computed(() => scopeKey.value === 'org'
  ? `In jeder Abteilung, der ${props.personName} angehört, und bei zentralen Daten, wenn ${props.personName} organisationsweit arbeitet.`
  : `Nur in ${departmentName(scopeKey.value)}.`)
const changes = computed(() => diffRights(savedForScope.value, draft.value))
const dirty = computed(() => changes.value.added.length + changes.value.removed.length > 0)
const summary = computed(() => {
  if (!dirty.value) return 'Keine Änderung'
  return `${changes.value.added.length} hinzu, ${changes.value.removed.length} weg`
})

watch(scopeKey, () => { draft.value = [...savedForScope.value] })

function openEditor(area = 'org') {
  scopeKey.value = area
  draft.value = [...savedForScope.value]
  focus.value = null
  editorOpen.value = true
}

async function persist(area: string, names: string[]) {
  const ok = await store.saveIndividual(area === 'org' ? null : Number(area), names)
  toast.add(ok
    ? { severity: 'success', summary: 'Einzelrechte gespeichert', life: 3000 }
    : { severity: 'error', summary: 'Einzelrechte nicht gespeichert', detail: store.error ?? undefined, life: 6000 })
  return ok
}

async function saveDraft() {
  if (await persist(scopeKey.value, draft.value)) editorOpen.value = false
}

async function remove(area: string, name: string) {
  if (!store.individual) return
  const current = area === 'org' ? store.individual.organization : store.individual.departments[area] ?? []
  await persist(area, current.filter(entry => entry !== name))
}
</script>

<style scoped>
.rights-card { display: flex; flex-direction: column; gap: var(--jf-space-2); padding: var(--jf-space-3); border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-lg); background: var(--jf-color-card); box-shadow: var(--jf-shadow-sm); }
.card-head { display: flex; flex-wrap: wrap; gap: var(--jf-space-2); justify-content: space-between; align-items: flex-start; }
.card-head h3 { margin: 0; font-size: var(--jf-text-lg); }
.card-head p, .muted { margin: var(--jf-space-0-5) 0 0; color: var(--jf-color-text-muted); }
.entries { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: var(--jf-space-1); }
.entries li { display: flex; flex-wrap: wrap; gap: var(--jf-space-2); align-items: center; justify-content: space-between; padding: var(--jf-space-1-5) var(--jf-space-2); border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-md); }
.entries li.sensitive { border-color: var(--jf-color-danger); background: var(--jf-color-danger-surface); }
.entries small { display: block; color: var(--jf-color-text-muted); }
.where { color: var(--jf-color-text-muted); }
.sensitive-tag { margin-left: var(--jf-space-1); padding: 0 var(--jf-space-0-5); border-radius: var(--jf-radius-sm); background: var(--jf-color-danger-surface); color: var(--jf-color-danger); font-size: var(--jf-text-xs); }
.editor { display: flex; flex-direction: column; gap: var(--jf-space-1-5); }
.field-label { font-size: var(--jf-text-sm); font-weight: var(--jf-weight-semibold); }
.scope-select { min-height: var(--jf-touch-target); padding: 0 var(--jf-space-1); border: 1px solid var(--p-form-field-border-color); border-radius: var(--jf-radius-md); background: var(--p-form-field-background); color: var(--jf-color-text); font: inherit; }
.scope-select:focus-visible { outline: var(--jf-focus-ring); }
.editor-layout { display: flex; flex-wrap: wrap; gap: var(--jf-space-3); align-items: flex-start; }
.matrix { flex: 3 1 34rem; min-width: 0; }
.explain { flex: 1 1 16rem; position: sticky; top: 0; }
.summary { margin-right: auto; color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); align-self: center; }
</style>

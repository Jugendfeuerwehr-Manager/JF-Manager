<template>
  <SettingsCard v-if="editable || entries.length" title="Ausnahmen" description="Einzelne Rechte zusätzlich zu den Rollen">
    <ul v-if="entries.length" class="entries">
      <li v-for="entry in entries" :key="`${entry.area}:${entry.name}`">
        <div>
          <strong>{{ entry.title }}</strong>
          <small>{{ entry.where }}<template v-if="entry.sensitive"> · <span class="sensitive"><i class="pi pi-lock" aria-hidden="true" />sensibel</span></template></small>
        </div>
        <Button v-if="editable" label="Entfernen" severity="secondary" text :disabled="store.saving" :aria-label="`${entry.title} ${entry.where} entfernen`" @click="remove(entry.area, entry.name)" />
      </li>
    </ul>
    <p v-else class="muted">Keine. Meist reichen die Rollen.</p>
    <Button v-if="editable" label="Ausnahmen bearbeiten" icon="pi pi-pencil" severity="secondary" outlined class="edit" @click="openEditor()" />

    <AppDialog v-model:visible="editorOpen" :header="`Ausnahmen für ${personName}`" :style="{ width: 'min(48rem, 96vw)', maxHeight: '92dvh' }">
      <div class="editor">
        <label for="exception-place" class="place-label">Wo gelten sie?</label>
        <Select v-model="areaKey" label-id="exception-place" :options="areas" option-label="label" option-value="value" aria-label="Wo gelten sie?" :disabled="store.saving || dirty" fluid />
        <small v-if="dirty" class="muted">Erst speichern oder verwerfen, dann den Ort wechseln.</small>
        <PermissionMatrix
          :key="areaKey"
          v-model:selected="draft"
          :areas="catalog.catalog?.areas ?? []"
          :index="catalog.index"
          :saved="savedForArea"
          :hidden="areaKey === ORGANIZATION ? [] : ORGANIZATION_ONLY"
          id-prefix="exception"
        />
        <Message v-if="store.error" severity="error" :closable="false">{{ store.error }}</Message>
      </div>
      <template #footer>
        <span class="summary" role="status">{{ summary }}</span>
        <Button :label="dirty ? 'Verwerfen' : 'Schließen'" severity="secondary" outlined :disabled="store.saving" @click="closeEditor" />
        <Button label="Speichern" icon="pi pi-check" :loading="store.saving" :disabled="!dirty" @click="saveDraft" />
      </template>
    </AppDialog>
  </SettingsCard>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import Button from 'primevue/button'
import AppDialog from '@/components/common/AppDialog.vue'
import Message from 'primevue/message'
import Select from 'primevue/select'
import { useToast } from 'primevue/usetoast'
import PermissionMatrix from '@/components/rights/molecules/PermissionMatrix.vue'
import SettingsCard from '@/components/settings/molecules/SettingsCard.vue'
import { usePermissionCatalogStore } from '@/stores/permissionCatalog'
import { useUserRightsStore } from '@/stores/userRights'
import { diffRights, ORGANIZATION } from '@/utils/permissionMatrix'

/** Single rights besides the roles; only role administrators change them. */
const props = withDefaults(defineProps<{ personName: string; readonly?: boolean }>(), { readonly: false })

const ORGANIZATION_ONLY = ['departments.can_access_all_departments', 'departments.can_manage_all_departments']

const store = useUserRightsStore()
const catalog = usePermissionCatalogStore()
const toast = useToast()

const editable = computed(() => !props.readonly && Boolean(store.options?.individual_allowed) && store.individual !== null)
const departments = computed(() => store.columns.filter(column => column.departmentId !== null))
const departmentName = (key: string) => departments.value.find(entry => entry.key === key)?.name ?? 'einer Abteilung'
const areas = computed(() => [
  { value: ORGANIZATION, label: 'In jeder eigenen Abteilung' },
  ...departments.value.map(entry => ({ value: entry.key, label: `Nur in ${entry.name}` })),
])

/** From the editable state, or read-only from the explanation of the roles. */
const savedAreas = computed<Record<string, string[]>>(() => {
  if (store.individual) return { [ORGANIZATION]: store.individual.organization, ...store.individual.departments }
  return Object.fromEntries(store.roles.filter(row => row.kind === 'individual').map(row => [String(row.department_id ?? ORGANIZATION), row.permissions]))
})
const entries = computed(() => Object.entries(savedAreas.value).flatMap(([area, names]) => names.map(name => ({
  area,
  name,
  title: catalog.title(name),
  where: area === ORGANIZATION ? 'in jeder eigenen Abteilung' : `nur in ${departmentName(area)}`,
  sensitive: Boolean(catalog.index.get(name)?.right.sensitive),
}))))

const editorOpen = ref(false)
const areaKey = ref<string>(ORGANIZATION)
const draft = ref<string[]>([])
const savedForArea = computed(() => savedAreas.value[areaKey.value] ?? [])
const changes = computed(() => diffRights(savedForArea.value, draft.value))
const dirty = computed(() => changes.value.added.length + changes.value.removed.length > 0)
const summary = computed(() => (dirty.value ? `${changes.value.added.length} dazu, ${changes.value.removed.length} weg` : 'Keine Änderung'))

watch(areaKey, () => { draft.value = [...savedForArea.value] })

function openEditor() {
  areaKey.value = departments.value.length === 1 ? departments.value[0]!.key : ORGANIZATION
  draft.value = [...savedForArea.value]
  editorOpen.value = true
}

function closeEditor() {
  if (!dirty.value) editorOpen.value = false
  draft.value = [...savedForArea.value]
}

async function persist(area: string, names: string[]) {
  const ok = await store.saveIndividual(area === ORGANIZATION ? null : Number(area), names)
  toast.add(ok
    ? { severity: 'success', summary: 'Ausnahmen gespeichert', life: 3000 }
    : { severity: 'error', summary: 'Ausnahmen nicht gespeichert', detail: store.error ?? undefined, life: 8000 })
  return ok
}

async function saveDraft() {
  if (await persist(areaKey.value, draft.value)) editorOpen.value = false
}

async function remove(area: string, name: string) {
  await persist(area, (savedAreas.value[area] ?? []).filter(entry => entry !== name))
}
</script>

<style scoped>
.entries { margin: 0; padding: 0; list-style: none; }
.entries li { display: flex; align-items: center; gap: var(--jf-space-1); padding: var(--jf-space-1) 0; border-top: 1px solid var(--jf-color-border); }
.entries li > div { flex: 1; min-width: 0; display: flex; flex-direction: column; }
.entries strong { font-weight: var(--jf-weight-semibold); }
.entries small, .muted, .summary { margin: 0; color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); }
.sensitive { color: var(--jf-color-warning); font-weight: var(--jf-weight-semibold); }
.sensitive i { margin-right: 4px; font-size: 0.75rem; }
.entries :deep(.p-button), .edit { min-height: var(--jf-touch-target); }
.editor { display: flex; flex-direction: column; gap: var(--jf-space-1); }
.place-label { font-weight: var(--jf-weight-semibold); }
.summary { margin-right: auto; }
</style>

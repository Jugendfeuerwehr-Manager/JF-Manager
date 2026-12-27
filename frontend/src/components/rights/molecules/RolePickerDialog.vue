<template>
  <Dialog
    :visible="visible"
    modal
    :position="narrow ? 'bottom' : 'center'"
    :draggable="false"
    :closable="!store.saving"
    class="role-picker"
    :style="{ width: narrow ? '100vw' : 'min(34rem, 94vw)', maxHeight: '90dvh', margin: narrow ? '0' : undefined }"
    @update:visible="close"
  >
    <template #header>
      <div class="head">
        <h2>{{ place ? place.name : 'Wo soll die Rolle gelten?' }}</h2>
        <p>{{ place ? `Welche Rollen hat ${personName} hier?` : `${personName} bekommt sie nur dort.` }}</p>
      </div>
    </template>

    <ul v-if="!place" class="rows">
      <li v-for="option in places" :key="option.key">
        <button type="button" class="row" @click="chosen = option.key">
          <span class="text"><strong>{{ option.name }}</strong><small v-if="option.departmentId === null">Gilt in jeder Abteilung</small></span>
          <i class="pi pi-chevron-right" aria-hidden="true" />
        </button>
      </li>
    </ul>

    <ul v-else class="rows">
      <li v-for="role in roles" :key="role.id">
        <label class="row" :class="{ locked: !role.cell.editable }">
          <span class="text">
            <strong>{{ role.name }}</strong>
            <small v-if="role.cell.externalOnly"><i class="pi pi-lock" aria-hidden="true" /> Kommt aus LDAP oder Single Sign-On und lässt sich nur dort ändern</small>
            <small v-else>{{ role.description }}</small>
          </span>
          <ToggleSwitch :model-value="role.cell.wanted" :disabled="!role.cell.editable || store.saving" @update:model-value="store.toggle(role.id, place.departmentId)" />
        </label>
      </li>
      <li v-if="!roles.length" class="empty">Hier darfst du keine Rolle vergeben.</li>
    </ul>

    <div v-if="place && effect.length" class="effect" aria-live="polite">
      <strong>Das ändert sich für {{ personName }}</strong>
      <ul>
        <li v-for="entry in effect" :key="entry.name" :class="entry.added ? 'added' : 'removed'">
          <i class="pi" :class="entry.added ? 'pi-plus' : 'pi-minus'" aria-hidden="true" />
          <span class="sr-only">{{ entry.added ? 'Dazu:' : 'Weg:' }}</span>{{ entry.title }}
          <span v-if="entry.sensitive" class="sensitive"><i class="pi pi-lock" aria-hidden="true" />sensibel</span>
        </li>
      </ul>
    </div>
    <Message v-if="store.error" severity="error" :closable="false">{{ store.error }}</Message>

    <template #footer>
      <div class="foot">
        <p v-if="place && store.pending.length" class="sum">{{ effectSum }}</p>
        <div class="actions">
          <Button label="Abbrechen" severity="secondary" outlined :disabled="store.saving" @click="close" />
          <Button v-if="place" label="Übernehmen" icon="pi pi-check" :loading="store.saving" :disabled="!store.pending.length" @click="save" />
        </div>
      </div>
    </template>
  </Dialog>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import Button from 'primevue/button'
import Dialog from 'primevue/dialog'
import Message from 'primevue/message'
import ToggleSwitch from 'primevue/toggleswitch'
import { useToast } from 'primevue/usetoast'
import { useMobile } from '@/composables/useMobile'
import { usePermissionCatalogStore } from '@/stores/permissionCatalog'
import { useUserRightsStore } from '@/stores/userRights'
import { diffRights, rightsAt } from '@/utils/permissionMatrix'

/** Give and take roles in one place, with what changes before it is applied. */
interface Props {
  visible: boolean
  personName: string
  /** Key of the place (department id or "org"); empty lets the person choose one. */
  placeKey: string
  /** Places offered when none is given. */
  placeKeys?: string[]
}

const props = withDefaults(defineProps<Props>(), { placeKeys: () => [] })
const emit = defineEmits<{ 'update:visible': [value: boolean]; saved: [] }>()

const store = useUserRightsStore()
const catalog = usePermissionCatalogStore()
const toast = useToast()
const { isMobile: narrow } = useMobile(600)
const chosen = ref('')

watch(() => props.visible, (visible) => {
  if (!visible) return
  store.discard()
  const [only] = props.placeKeys
  chosen.value = props.placeKey || (props.placeKeys.length === 1 && only ? only : '')
}, { immediate: true })

const places = computed(() => store.columns.filter(column => props.placeKeys.includes(column.key)))
const place = computed(() => store.columns.find(column => column.key === chosen.value) ?? null)

const roles = computed(() => {
  const target = place.value
  if (!target) return []
  const rows = new Map<number, { id: number; name: string; description: string }>()
  for (const role of store.options?.roles ?? []) {
    if (role.department_ids.includes(target.departmentId)) rows.set(role.id, role)
  }
  // Roles granted elsewhere (LDAP/OIDC) or no longer assignable stay visible.
  for (const row of store.roles) {
    if (!row.template_id || row.kind === 'individual' || row.department_id !== target.departmentId || rows.has(row.template_id)) continue
    rows.set(row.template_id, { id: row.template_id, name: row.role, description: '' })
  }
  return [...rows.values()]
    .map(role => ({ ...role, cell: store.cell(role.id, target.departmentId) }))
    .sort((a, b) => a.name.localeCompare(b.name, 'de'))
})

const effect = computed(() => {
  if (!place.value) return []
  const departmentId = place.value.departmentId
  const diff = diffRights(rightsAt(store.roles, departmentId).keys(), rightsAt(store.previewRoles, departmentId).keys())
  const entries = (names: string[], added: boolean) => names
    .filter(name => !catalog.index.get(name)?.area.technical)
    .map(name => ({ name, added, title: catalog.title(name), sensitive: Boolean(catalog.index.get(name)?.right.sensitive) }))
    // What needs a second look comes first.
    .sort((a, b) => Number(b.sensitive) - Number(a.sensitive) || a.title.localeCompare(b.title, 'de'))
  return [...entries(diff.added, true), ...entries(diff.removed, false)]
})

/** Stays in view below the list, which may push the details out of sight. */
const effectSum = computed(() => {
  const added = effect.value.filter(entry => entry.added).length
  const removed = effect.value.length - added
  const sensitive = effect.value.filter(entry => entry.added && entry.sensitive).length
  const parts = [
    added ? `${added} ${added === 1 ? 'Recht' : 'Rechte'} dazu${sensitive ? `, davon ${sensitive} sensibel` : ''}` : '',
    removed ? `${removed} ${removed === 1 ? 'Recht' : 'Rechte'} weniger` : '',
  ].filter(Boolean)
  return parts.length ? parts.join(' · ') : 'An den Rechten ändert sich nichts'
})

function close() {
  if (store.saving) return
  store.discard()
  store.error = null
  emit('update:visible', false)
}

async function save() {
  const count = store.pending.length
  if ((await store.saveRoles()) !== count) return
  toast.add({ severity: 'success', summary: 'Rollen gespeichert', detail: `${props.personName}: ${place.value?.name ?? ''}`, life: 3000 })
  emit('saved')
  emit('update:visible', false)
}
</script>

<style scoped>
.head h2 { margin: 0; font-size: var(--jf-text-lg); line-height: var(--jf-leading-tight); }
.head p { margin: 2px 0 0; color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); }
.rows { margin: 0; padding: 0; list-style: none; }
.rows li + li { border-top: 1px solid var(--jf-color-border); }
.row { display: flex; align-items: center; gap: var(--jf-space-2); width: 100%; min-height: 3.75rem; padding: var(--jf-space-1) 0; border: 0; background: transparent; color: var(--jf-color-text); font: inherit; text-align: left; cursor: pointer; }
.row.locked { cursor: default; }
.row:focus-visible { outline: var(--jf-focus-ring); outline-offset: -2px; }
.text { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 2px; }
.text small { color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); }
.text small i { font-size: 0.75rem; }
.row > .pi { color: var(--jf-color-text-muted); font-size: 0.75rem; }
.empty { padding: var(--jf-space-2) 0; color: var(--jf-color-text-muted); }
.effect { margin-top: var(--jf-space-1-5); padding: var(--jf-space-1-5); border-radius: var(--jf-radius-md); background: var(--jf-color-ground); }
.effect ul { max-height: 11rem; margin: var(--jf-space-1) 0 0; padding: 0; overflow-y: auto; list-style: none; }
.effect li { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; padding: 3px 0; font-size: var(--jf-text-sm); }
.effect li > .pi { font-size: 0.75rem; }
.added > .pi { color: var(--jf-color-success); }
.removed > .pi { color: var(--jf-color-danger); }
.sensitive { display: inline-flex; align-items: center; gap: 4px; color: var(--jf-color-warning); font-weight: var(--jf-weight-semibold); }
.sensitive i { font-size: 0.75rem; }
.foot { width: 100%; }
.sum { margin: 0 0 var(--jf-space-1); color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); font-weight: var(--jf-weight-semibold); }
.actions { display: flex; gap: var(--jf-space-1); width: 100%; }
.actions :deep(.p-button) { flex: 1; min-height: var(--jf-touch-target); }
.sr-only { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); white-space: nowrap; }
</style>

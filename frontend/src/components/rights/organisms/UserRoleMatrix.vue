<template>
  <section class="rights-card" aria-labelledby="role-matrix-heading">
    <header class="card-head">
      <div>
        <h3 id="role-matrix-heading">Rollen</h3>
        <p>Ein Haken bedeutet: Diese Rollenvorlage gilt für {{ personName }} in dieser Abteilung. Ein Klick auf eine Vorlage zeigt rechts, was sie erlaubt.</p>
      </div>
    </header>

    <p v-if="!rows.length" class="muted">Keine Rollenvorlagen, die du hier zuweisen darfst.</p>

    <div v-else class="matrix-layout">
      <div class="grid-scroll">
        <div class="rights-grid" role="table" :aria-label="`Rollen von ${personName}`">
          <div class="row head" role="row" :style="gridStyle">
            <span role="columnheader">Rollenvorlage</span>
            <span v-for="column in store.columns" :key="column.key" role="columnheader" class="col-head">
              <strong>{{ column.name }}</strong>
              <small>{{ columnNote(column.departmentId) }}</small>
            </span>
          </div>
          <template v-for="group in groups" :key="group.key">
            <div class="group-title" role="row"><span role="rowheader">{{ group.title }}</span></div>
            <div
              v-for="row in group.rows"
              :key="row.id"
              class="row"
              :class="{ focused: focusedId === row.id }"
              :style="gridStyle"
              role="row"
            >
              <span role="rowheader">
                <button type="button" class="template" @click="focusedId = row.id">
                  <strong>{{ row.name }}</strong>
                  <small>{{ rightsCount(row.permissions.length) }}<template v-if="row.description"> · {{ row.description }}</template></small>
                </button>
              </span>
              <span v-for="column in store.columns" :key="column.key" role="cell" class="center">
                <template v-if="applies(row.scope, column.departmentId)">
                  <button
                    type="button"
                    class="box"
                    :class="cellClass(row.id, column.departmentId)"
                    :aria-pressed="store.cell(row.id, column.departmentId).wanted"
                    :aria-label="cellLabel(row.name, column.name, row.id, column.departmentId)"
                    :disabled="readonly || !store.cell(row.id, column.departmentId).editable"
                    :title="store.cell(row.id, column.departmentId).externalOnly ? 'Wird über LDAP/OIDC vergeben' : undefined"
                    @click="toggle(row.id, column.departmentId)"
                  >
                    <i v-if="store.cell(row.id, column.departmentId).wanted" class="pi pi-check" aria-hidden="true" />
                  </button>
                </template>
                <span v-else class="none" aria-hidden="true">–</span>
              </span>
            </div>
          </template>
        </div>
      </div>

      <aside class="template-panel" aria-live="polite">
        <template v-if="focused">
          <p class="kicker">Rollenvorlage · {{ focused.scope === 'organization' ? 'für die ganze Organisation' : 'je Abteilung' }}</p>
          <h4>{{ focused.name }}</h4>
          <p v-if="focused.description">{{ focused.description }}</p>
          <p class="kicker">Wer diese Rolle hat, darf</p>
          <ul class="right-list">
            <li v-for="name in focused.permissions" :key="name">
              <i class="pi pi-check" aria-hidden="true" />
              <span>
                <strong>{{ catalog.title(name) }}</strong>
                <small v-if="catalog.index.get(name)">{{ catalog.index.get(name)!.right.allows }}</small>
                <span v-if="catalog.index.get(name)?.right.sensitive" class="sensitive-tag">sensibel</span>
              </span>
            </li>
          </ul>
          <p class="held">{{ heldText(focused.id) }}</p>
        </template>
        <p v-else class="muted">Eine Rollenvorlage anklicken, um zu sehen, was sie erlaubt.</p>
      </aside>
    </div>

    <PendingChangesBar
      v-if="changes.length"
      :title="`${changes.length} ungespeicherte ${changes.length === 1 ? 'Änderung' : 'Änderungen'}`"
      :items="changes"
      :saving="store.saving"
      @save="save"
      @discard="store.discard()"
    />
  </section>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import { useToast } from 'primevue/usetoast'
import PendingChangesBar from '@/components/rights/molecules/PendingChangesBar.vue'
import { usePermissionCatalogStore } from '@/stores/permissionCatalog'
import { useUserRightsStore } from '@/stores/userRights'
import { ORGANIZATION } from '@/utils/permissionMatrix'

interface Props {
  personName: string
  readonly?: boolean
}

const props = withDefaults(defineProps<Props>(), { readonly: false })
const store = useUserRightsStore()
const catalog = usePermissionCatalogStore()
const toast = useToast()
const focusedId = ref<number | null>(null)

interface TemplateRow {
  id: number
  name: string
  description: string
  scope: 'organization' | 'department'
  permissions: string[]
}

const rows = computed<TemplateRow[]>(() => {
  const rows = new Map<number, TemplateRow>()
  for (const role of store.options?.roles ?? []) {
    rows.set(role.id, { id: role.id, name: role.name, description: role.description, scope: role.scope, permissions: role.permissions ?? [] })
  }
  for (const row of store.roles) {
    if (!row.template_id || row.kind === 'individual' || rows.has(row.template_id)) continue
    rows.set(row.template_id, {
      id: row.template_id,
      name: row.role,
      description: '',
      scope: row.department_id === null ? 'organization' : 'department',
      permissions: row.permissions,
    })
  }
  return [...rows.values()].sort((a, b) => a.name.localeCompare(b.name, 'de'))
})

const groups = computed(() => [
  { key: 'department', title: 'Für eine Abteilung', rows: rows.value.filter(row => row.scope === 'department') },
  { key: 'organization', title: 'Für die ganze Organisation', rows: rows.value.filter(row => row.scope === 'organization') },
].filter(group => group.rows.length))

const focused = computed(() => rows.value.find(row => row.id === focusedId.value) ?? null)
const gridStyle = computed(() => ({ gridTemplateColumns: `minmax(14rem, 2.4fr) repeat(${store.columns.length}, minmax(6.5rem, 1fr))` }))

const applies = (scope: TemplateRow['scope'], departmentId: number | null) => (scope === 'organization') === (departmentId === null)
const rightsCount = (count: number) => `${count} ${count === 1 ? 'Recht' : 'Rechte'}`

function columnNote(departmentId: number | null) {
  if (departmentId === null) return 'gilt überall'
  const count = rows.value.filter(row => store.cell(row.id, departmentId).wanted).length
  return count ? `${count} ${count === 1 ? 'Rolle' : 'Rollen'}` : 'keine Rolle'
}

function cellClass(templateId: number, departmentId: number | null) {
  const cell = store.cell(templateId, departmentId)
  return { on: cell.wanted, changed: cell.changed, external: cell.externalOnly }
}

function cellLabel(role: string, column: string, templateId: number, departmentId: number | null) {
  const cell = store.cell(templateId, departmentId)
  const where = departmentId === null ? 'in der ganzen Organisation' : `in ${column}`
  if (cell.externalOnly) return `${role} ${where}: über LDAP/OIDC vergeben`
  return `${role} ${where} ${cell.wanted ? 'entfernen' : 'anwenden'}`
}

function toggle(templateId: number, departmentId: number | null) {
  focusedId.value = templateId
  if (props.readonly) return
  store.toggle(templateId, departmentId)
}

function heldText(templateId: number) {
  const places = store.columns
    .filter(column => store.cell(templateId, column.departmentId).assigned)
    .map(column => (column.departmentId === null ? 'der ganzen Organisation' : column.name))
  return places.length ? `${props.personName} hat diese Rolle in: ${places.join(', ')}.` : `${props.personName} hat diese Rolle bisher nicht.`
}

const changes = computed(() => store.pending.map(key => {
  const [template, area] = key.split(':')
  const row = rows.value.find(entry => entry.id === Number(template))
  const departmentId = area === ORGANIZATION ? null : Number(area)
  const column = store.columns.find(entry => entry.departmentId === departmentId)
  const adding = !store.cell(Number(template), departmentId).assigned
  return `${adding ? '+' : '−'} ${row?.name ?? 'Rolle'} · ${departmentId === null ? 'ganze Organisation' : column?.name ?? 'Abteilung'}`
}))

async function save() {
  const count = store.pending.length
  const saved = await store.saveRoles()
  if (saved === count) {
    toast.add({ severity: 'success', summary: 'Rollen gespeichert', detail: `${saved} ${saved === 1 ? 'Änderung' : 'Änderungen'} übernommen.`, life: 3000 })
    return
  }
  toast.add({ severity: 'error', summary: 'Nicht alles gespeichert', detail: store.error ?? undefined, life: 6000 })
}

</script>

<style scoped>
.rights-card { display: flex; flex-direction: column; gap: var(--jf-space-2); padding: var(--jf-space-3); border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-lg); background: var(--jf-color-card); box-shadow: var(--jf-shadow-sm); }
.card-head h3 { margin: 0; font-size: var(--jf-text-lg); }
.card-head p, .muted { margin: var(--jf-space-0-5) 0 0; color: var(--jf-color-text-muted); }
.matrix-layout { display: flex; flex-wrap: wrap; gap: var(--jf-space-3); align-items: flex-start; }
.grid-scroll { flex: 3 1 34rem; min-width: 0; overflow-x: auto; border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-lg); }
.rights-grid { min-width: 30rem; }
.row { display: grid; align-items: center; border-top: 1px solid var(--jf-color-border); }
.row.head { border-top: 0; background: var(--jf-color-ground); font-size: var(--jf-text-xs); color: var(--jf-color-text-muted); }
.row.head > span { padding: var(--jf-space-1); }
.row.head > span:first-child { padding-left: var(--jf-space-2); align-self: end; font-weight: var(--jf-weight-semibold); text-transform: uppercase; }
.col-head { display: flex; flex-direction: column; align-items: center; text-align: center; hyphens: auto; }
.col-head strong { color: var(--jf-color-text); font-size: var(--jf-text-sm); }
.group-title { padding: var(--jf-space-1) var(--jf-space-2); border-top: 1px solid var(--jf-color-border); background: var(--jf-color-ground); font-size: var(--jf-text-xs); font-weight: var(--jf-weight-bold); letter-spacing: 0.06em; text-transform: uppercase; color: var(--jf-color-text-muted); }
.row.focused { background: var(--jf-color-selected); }
.template { width: 100%; display: flex; flex-direction: column; padding: var(--jf-space-1) var(--jf-space-2); border: 0; background: transparent; color: inherit; font: inherit; text-align: left; cursor: pointer; }
.template small { color: var(--jf-color-text-muted); }
.template:focus-visible { outline: var(--jf-focus-ring); outline-offset: -2px; }
.center { display: flex; justify-content: center; padding: var(--jf-space-1) 0; }
.box { width: 2.5rem; height: 2.5rem; display: inline-flex; align-items: center; justify-content: center; border: 2px solid var(--jf-color-border); border-radius: var(--jf-radius-md); background: var(--jf-color-card); color: var(--jf-color-on-primary); cursor: pointer; }
.box.on { background: var(--jf-color-primary); border-color: var(--jf-color-primary); }
.box.external { border-style: dashed; }
.box.changed { box-shadow: 0 0 0 3px var(--jf-color-warning); }
.box:disabled { cursor: not-allowed; opacity: 0.75; }
.box:focus-visible { outline: var(--jf-focus-ring); outline-offset: 2px; }
.none { color: var(--jf-color-text-muted); }
.template-panel { flex: 1 1 18rem; display: flex; flex-direction: column; gap: var(--jf-space-1); padding: var(--jf-space-2) var(--jf-space-3); border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-lg); background: var(--jf-color-ground); }
.template-panel h4 { margin: 0; font-size: var(--jf-text-lg); }
.template-panel p { margin: 0; }
.kicker { font-size: var(--jf-text-xs); font-weight: var(--jf-weight-bold); letter-spacing: 0.06em; text-transform: uppercase; color: var(--jf-color-text-muted); }
.right-list { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: var(--jf-space-1); max-height: 26rem; overflow-y: auto; }
.right-list li { display: flex; gap: var(--jf-space-1); align-items: flex-start; }
.right-list i { margin-top: 0.2rem; color: var(--jf-color-success); }
.right-list span { display: flex; flex-direction: column; }
.right-list small { color: var(--jf-color-text-muted); }
.sensitive-tag { align-self: flex-start; padding: 0 var(--jf-space-0-5); border-radius: var(--jf-radius-sm); background: var(--jf-color-danger-surface); color: var(--jf-color-danger); font-size: var(--jf-text-xs); }
.held { padding-top: var(--jf-space-1); border-top: 1px solid var(--jf-color-border); font-size: var(--jf-text-sm); }
</style>

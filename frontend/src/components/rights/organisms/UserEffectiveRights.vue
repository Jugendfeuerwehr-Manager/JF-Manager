<template>
  <section class="rights-card" aria-labelledby="effective-heading">
    <header class="card-head">
      <div>
        <h3 id="effective-heading">Was darf {{ personName }}?</h3>
        <p>
          Aus Rollen und Einzelrechten zusammengesetzt<template v-if="store.pending.length">, mit den ungespeicherten Änderungen</template>.
          Rot markierte Rechte betreffen besonders geschützte Daten.
        </p>
      </div>
      <div class="tools">
        <label class="visually-hidden" for="effective-search">Rechte durchsuchen</label>
        <InputText id="effective-search" v-model="search" type="search" placeholder="Rechte durchsuchen …" />
        <Button :label="onlySensitive ? 'Alle zeigen' : 'Nur sensible'" severity="secondary" outlined :aria-pressed="onlySensitive" @click="onlySensitive = !onlySensitive" />
      </div>
    </header>

    <Message v-if="effective.superuser" severity="warn" :closable="false">
      {{ personName }} ist Notfallkonto (Superuser) und darf alles – unabhängig von Rollen und Einzelrechten.
    </Message>
    <p v-else-if="!sections.length" class="muted">{{ search || onlySensitive ? 'Keine passenden Rechte.' : `${personName} hat noch keine Rechte.` }}</p>

    <div v-else class="grid-scroll">
      <div class="rights-grid" role="table" :aria-label="`Rechte von ${personName}`">
        <div class="row head" role="row" :style="gridStyle">
          <span role="columnheader">Darf …</span>
          <span v-for="column in columns" :key="column.key" role="columnheader">{{ column.name }}</span>
        </div>
        <template v-for="section in sections" :key="section.key">
          <div class="section-title" role="row"><span role="rowheader">{{ section.label }}</span></div>
          <div v-for="row in section.rows" :key="row.name" class="row" :style="gridStyle" role="row">
            <span role="rowheader" class="right">
              <strong>{{ row.title }}</strong>
              <span v-if="row.sensitive" class="sensitive-tag">sensibel</span>
              <small>{{ row.allows }}</small>
            </span>
            <span v-for="column in columns" :key="column.key" role="cell" class="sources">
              <template v-if="row.sources[column.key]?.length">
                <span v-for="source in row.sources[column.key]" :key="source" class="chip" :class="{ individual: source === 'Einzelrechte' }">{{ source }}</span>
              </template>
              <span v-else class="none" aria-label="nicht erlaubt">—</span>
            </span>
          </div>
        </template>
      </div>
    </div>
    <p v-if="sections.length && !effective.superuser" class="footnote">
      „Ganze Organisation“ gilt in jeder Abteilung, der {{ personName }} angehört. Zentrale Daten erreicht {{ personName }} nur mit organisationsweitem Zugriff.
    </p>
  </section>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import Button from 'primevue/button'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import { usePermissionCatalogStore } from '@/stores/permissionCatalog'
import { useUserRightsStore } from '@/stores/userRights'
import type { RoleExplanation } from '@/types/role-assignments'
import { effectiveRights, ORGANIZATION } from '@/utils/permissionMatrix'

interface Props {
  personName: string
}

defineProps<Props>()
const store = useUserRightsStore()
const catalog = usePermissionCatalogStore()
const search = ref('')
const onlySensitive = ref(false)

/** Saved rows plus pending role changes, so the preview matches the matrix. */
const previewRows = computed<RoleExplanation[]>(() => {
  const rows = [...store.roles]
  for (const key of store.pending) {
    const [template, area] = key.split(':')
    const templateId = Number(template)
    const departmentId = area === ORGANIZATION ? null : Number(area)
    const role = store.options?.roles.find(entry => entry.id === templateId)
    if (store.cell(templateId, departmentId).assigned) {
      const index = rows.findIndex(row => row.template_id === templateId && row.department_id === departmentId)
      if (index >= 0) rows.splice(index, 1)
      continue
    }
    rows.push({
      kind: 'role',
      role: role?.name ?? 'Rolle',
      template_id: templateId,
      department_id: departmentId,
      department: '',
      sources: [{ source: 'local', source_key: '' }],
      permissions: role?.permissions ?? [],
    })
  }
  return rows
})

const effective = computed(() => effectiveRights(previewRows.value))

const columns = computed(() => {
  const list = store.columns.map(column => ({ ...column }))
  if (!list.some(column => column.departmentId === null)) list.unshift({ key: ORGANIZATION, departmentId: null, name: 'Ganze Organisation' })
  return list
})
const gridStyle = computed(() => ({ gridTemplateColumns: `minmax(12rem, 2fr) repeat(${columns.value.length}, minmax(6.5rem, 1fr))` }))

const sections = computed(() => {
  const query = search.value.trim().toLocaleLowerCase('de')
  const groups = new Map<string, { key: string; label: string; order: number; rows: { name: string; title: string; allows: string; sensitive: boolean; sources: Record<string, string[]> }[] }>()
  const areaOrder = new Map((catalog.catalog?.areas ?? []).map((area, index) => [area.key, index]))
  for (const [name, areas] of effective.value.rights) {
    const known = catalog.index.get(name)
    const title = catalog.title(name)
    const allows = known?.right.allows ?? ''
    const sensitive = Boolean(known?.right.sensitive)
    if (onlySensitive.value && !sensitive) continue
    if (query && !`${title} ${allows} ${name}`.toLocaleLowerCase('de').includes(query)) continue
    const areaKey = known?.area.key ?? 'technical'
    const group = groups.get(areaKey) ?? { key: areaKey, label: known?.area.label ?? 'Weitere', order: areaOrder.get(areaKey) ?? 99, rows: [] }
    const sources: Record<string, string[]> = {}
    for (const [area, names] of areas) sources[String(area)] = names
    group.rows.push({ name, title, allows, sensitive, sources })
    groups.set(areaKey, group)
  }
  return [...groups.values()]
    .sort((a, b) => a.order - b.order)
    .map(group => ({ ...group, rows: group.rows.sort((a, b) => a.title.localeCompare(b.title, 'de')) }))
})
</script>

<style scoped>
.rights-card { display: flex; flex-direction: column; gap: var(--jf-space-2); padding: var(--jf-space-3); border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-lg); background: var(--jf-color-card); box-shadow: var(--jf-shadow-sm); }
.card-head { display: flex; flex-wrap: wrap; gap: var(--jf-space-2); justify-content: space-between; align-items: flex-end; }
.card-head h3 { margin: 0; font-size: var(--jf-text-lg); }
.card-head p, .muted, .footnote { margin: var(--jf-space-0-5) 0 0; color: var(--jf-color-text-muted); }
.footnote { font-size: var(--jf-text-sm); }
.tools { display: flex; flex-wrap: wrap; gap: var(--jf-space-1); }
.visually-hidden { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); white-space: nowrap; }
.grid-scroll { overflow-x: auto; border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-lg); }
.rights-grid { min-width: 34rem; }
.row > * { min-width: 0; }
.row { display: grid; align-items: start; border-top: 1px solid var(--jf-color-border); }
.row.head { border-top: 0; background: var(--jf-color-ground); font-size: var(--jf-text-xs); font-weight: var(--jf-weight-semibold); color: var(--jf-color-text-muted); }
.row > span { padding: var(--jf-space-1); }
.row > span:first-child { padding-left: var(--jf-space-2); }
.section-title { padding: var(--jf-space-1) var(--jf-space-2); border-top: 1px solid var(--jf-color-border); background: var(--jf-color-ground); font-size: var(--jf-text-xs); font-weight: var(--jf-weight-bold); letter-spacing: 0.06em; text-transform: uppercase; color: var(--jf-color-text-muted); }
.right small { display: block; color: var(--jf-color-text-muted); }
.sensitive-tag { margin-left: var(--jf-space-1); padding: 0 var(--jf-space-0-5); border-radius: var(--jf-radius-sm); background: var(--jf-color-danger-surface); color: var(--jf-color-danger); font-size: var(--jf-text-xs); }
.sources { display: flex; flex-wrap: wrap; gap: var(--jf-space-0-5); }
.chip { display: inline-block; max-width: 100%; overflow-wrap: break-word; hyphens: auto; padding: 0 var(--jf-space-1); border-radius: 999px; background: var(--jf-color-info-surface); color: var(--jf-color-info); font-size: var(--jf-text-xs); font-weight: var(--jf-weight-medium); }
.chip.individual { background: var(--jf-color-warning-surface); color: var(--jf-color-text); }
.none { color: var(--jf-color-text-muted); }
</style>

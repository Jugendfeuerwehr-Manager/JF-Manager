<template>
  <SettingsCard :title="`Was darf ${personName}?`">
    <Message v-if="superuser" severity="warn" :closable="false">Notfallkonto. Es darf alles, unabhängig von Rollen.</Message>
    <template v-else>
      <div v-if="places.length > 1" class="places" role="group" aria-label="Ort">
        <button v-for="place in places" :key="place.key" type="button" class="chip" :aria-pressed="place.key === placeKey" @click="chosenPlace = place.key">{{ place.name }}</button>
      </div>
      <label class="search">
        <i class="pi pi-search" aria-hidden="true" />
        <input v-model="search" type="search" aria-label="Recht nachschlagen" placeholder="Nachschlagen, z. B. Gesundheit" />
      </label>

      <ul v-if="search.trim()" class="rows" aria-live="polite">
        <li v-for="answer in answers" :key="answer.name">
          <span class="answer" :class="{ yes: answer.sources.length }"><i class="pi" :class="answer.sources.length ? 'pi-check' : 'pi-times'" aria-hidden="true" />{{ answer.sources.length ? 'Ja' : 'Nein' }}</span>
          <span class="answer-text">
            <strong>{{ answer.title }}<i v-if="answer.sensitive" class="pi pi-lock sensitive" aria-label="besonders geschützt" /></strong>
            <small>{{ answer.allows }}</small>
            <small v-if="answer.sources.length">{{ sourceText(answer.sources) }}</small>
          </span>
          <Button v-if="!answer.sources.length && canAllow" label="Als Ausnahme erlauben" severity="secondary" outlined :loading="store.saving" @click="allow(answer.name)" />
        </li>
        <li v-if="!answers.length" class="muted">Dazu gibt es kein Recht.</li>
      </ul>

      <template v-else>
        <LevelLegend />
        <p v-if="!granted.size" class="muted">{{ personName }} hat hier noch keine Rechte.</p>
        <section v-for="area in areas" :key="area.key" class="area">
          <h3>{{ area.label }}</h3>
          <div v-for="object in area.objects" :key="object.key" class="object">
            <button type="button" class="object-row" :aria-expanded="openObject === object.key" @click="openObject = openObject === object.key ? '' : object.key">
              <span class="object-label">{{ object.label }}</span>
              <span class="word">{{ object.level === 'none' ? '' : LEVEL_LABELS[object.level] }}</span>
              <LevelIcons v-if="object.level !== 'none'" :level="object.level" />
              <span v-if="object.extras.length" class="extras">
                <span v-for="extra in object.extras" :key="extra.name"><i class="pi" :class="extra.sensitive ? 'pi-lock sensitive' : 'pi-check'" aria-hidden="true" />{{ extra.label }}</span>
              </span>
            </button>
            <ul v-if="openObject === object.key" class="rows details">
              <li v-for="right in object.rights" :key="right.name">
                <span class="answer" :class="{ yes: right.sources.length }"><i class="pi" :class="right.sources.length ? 'pi-check' : 'pi-times'" aria-hidden="true" />{{ right.sources.length ? 'Ja' : 'Nein' }}</span>
                <span class="answer-text">
                  <strong>{{ right.label }}<i v-if="right.sensitive" class="pi pi-lock sensitive" aria-label="besonders geschützt" /></strong>
                  <small>{{ right.allows }}</small>
                  <small v-if="right.sources.length">{{ sourceText(right.sources) }}</small>
                </span>
                <Button v-if="!right.sources.length && canAllow" label="Als Ausnahme erlauben" severity="secondary" outlined :loading="store.saving" @click="allow(right.name)" />
              </li>
            </ul>
          </div>
          <p v-if="area.nothing" class="muted">Nicht erlaubt: {{ area.nothing }}</p>
        </section>
        <p v-if="placeKey === ORGANIZATION && granted.size" class="muted">Gilt in jeder Abteilung, der {{ personName }} angehört. Zentrale Daten erreicht nur, wer organisationsweit arbeitet.</p>
      </template>
    </template>
  </SettingsCard>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import Button from 'primevue/button'
import Message from 'primevue/message'
import { useToast } from 'primevue/usetoast'
import LevelIcons from '@/components/rights/atoms/LevelIcons.vue'
import LevelLegend from '@/components/rights/atoms/LevelLegend.vue'
import SettingsCard from '@/components/settings/molecules/SettingsCard.vue'
import { usePermissionCatalogStore } from '@/stores/permissionCatalog'
import { useUserRightsStore } from '@/stores/userRights'
import type { CatalogRight } from '@/types/permission-catalog'
import { effectiveRights, LEVEL_LABELS, levelOf, ORGANIZATION, rightsAt, toggleRight } from '@/utils/permissionMatrix'

/** What all roles and exceptions add up to in one place, and where each right comes from. */
const props = withDefaults(defineProps<{ personName: string; readonly?: boolean }>(), { readonly: false })

const store = useUserRightsStore()
const catalog = usePermissionCatalogStore()
const toast = useToast()

const search = ref('')
const chosenPlace = ref('')
const openObject = ref('')

const superuser = computed(() => effectiveRights(store.roles).superuser)
/** Only places where something is granted; everywhere else the organisation-wide rights count. */
const places = computed(() => {
  const active = new Set(store.roles.filter(row => row.permissions.length).map(row => String(row.department_id ?? ORGANIZATION)))
  return store.columns.filter(column => active.has(column.key))
})
const placeKey = computed(() => places.value.find(place => place.key === chosenPlace.value)?.key ?? places.value[0]?.key ?? ORGANIZATION)
const departmentId = computed(() => (placeKey.value === ORGANIZATION ? null : Number(placeKey.value)))
const granted = computed(() => rightsAt(store.roles, departmentId.value))
const canAllow = computed(() => !props.readonly && store.individual !== null && Boolean(store.options?.individual_allowed))

watch(() => store.userId, () => { search.value = ''; chosenPlace.value = ''; openObject.value = '' })

const withSources = (right: CatalogRight) => ({ ...right, sources: granted.value.get(right.name) ?? [] })

const areas = computed(() => (catalog.catalog?.areas ?? []).flatMap(area => {
  const objects = area.objects.map(object => ({
    key: object.key,
    label: object.label,
    level: levelOf(object.rights, granted.value.keys()),
    rights: object.rights.map(withSources),
    extras: object.rights.filter(right => right.action === 'extra' && granted.value.has(right.name)),
  }))
  const active = objects.filter(object => object.rights.some(right => right.sources.length))
  if (!active.length) return []
  const nothing = area.technical ? '' : objects.filter(object => !active.includes(object)).map(object => object.label).join(', ')
  return [{ key: area.key, label: area.label, objects: active, nothing }]
}))

const answers = computed(() => {
  const query = search.value.trim().toLocaleLowerCase('de')
  const hits = []
  for (const [name, entry] of catalog.index) {
    const title = catalog.title(name)
    if (entry.area.technical && !granted.value.has(name)) continue
    if (!`${title} ${entry.right.allows} ${entry.area.label}`.toLocaleLowerCase('de').includes(query)) continue
    hits.push({ name, title, allows: entry.right.allows, sensitive: entry.right.sensitive, sources: granted.value.get(name) ?? [] })
  }
  return hits.slice(0, 20)
})

function sourceText(sources: string[]) {
  return `Durch ${sources.join(', ')}`
}

async function allow(name: string) {
  if (!store.individual) return
  const current = departmentId.value === null ? store.individual.organization : store.individual.departments[placeKey.value] ?? []
  // What the right needs comes along, unless a role already grants it here.
  const needed = [...toggleRight(current, name, true, catalog.index)].filter(entry => entry === name || current.includes(entry) || !granted.value.has(entry))
  const ok = await store.saveIndividual(departmentId.value, needed.sort())
  toast.add(ok
    ? { severity: 'success', summary: 'Ausnahme gespeichert', detail: catalog.title(name), life: 3000 }
    : { severity: 'error', summary: 'Ausnahme nicht gespeichert', detail: store.error ?? undefined, life: 6000 })
}
</script>

<style scoped>
.places { display: flex; gap: var(--jf-space-1); overflow-x: auto; margin: 0 calc(-1 * var(--jf-space-2)); padding: 2px var(--jf-space-2); scrollbar-width: none; }
.chip { flex-shrink: 0; min-height: var(--jf-touch-target); padding: 0 var(--jf-space-2); border: 1px solid var(--p-form-field-border-color); border-radius: 999px; background: var(--jf-color-card); color: var(--jf-color-text); font: inherit; font-size: var(--jf-text-sm); font-weight: var(--jf-weight-semibold); white-space: nowrap; cursor: pointer; }
.chip[aria-pressed='true'] { border-color: var(--jf-color-primary); background: var(--jf-color-selected); color: var(--jf-color-selected-text); }
.chip:focus-visible, .object-row:focus-visible { outline: var(--jf-focus-ring); outline-offset: 1px; }
.search { display: flex; align-items: center; gap: var(--jf-space-1); min-height: var(--jf-touch-target); padding: 0 var(--jf-space-1-5); border: 1px solid var(--p-form-field-border-color); border-radius: var(--jf-radius-md); background: var(--p-form-field-background); color: var(--jf-color-text-muted); }
.search:focus-within { outline: var(--jf-focus-ring); outline-offset: 2px; }
.search input { flex: 1; min-width: 0; border: 0; outline: 0; background: transparent; color: var(--jf-color-text); font: inherit; }
.muted, small { margin: 0; color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); }
.area { padding-top: var(--jf-space-1-5); border-top: 1px solid var(--jf-color-border); }
h3 { margin: 0 0 var(--jf-space-0-5); color: var(--jf-color-text-muted); text-transform: uppercase; font-size: var(--jf-text-xs); letter-spacing: 0.08em; font-weight: var(--jf-weight-bold); }
.object-row { display: flex; flex-wrap: wrap; align-items: center; gap: 4px var(--jf-space-1); width: 100%; min-height: var(--jf-touch-target); padding: 6px 0; border: 0; background: transparent; color: var(--jf-color-text); font: inherit; text-align: left; cursor: pointer; }
.object-label { flex: 1; font-weight: var(--jf-weight-semibold); }
.word { color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); }
.extras { flex: 1 0 100%; display: flex; flex-wrap: wrap; gap: 2px var(--jf-space-1-5); color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); }
.extras span { display: inline-flex; align-items: center; gap: 5px; }
.extras i { font-size: 0.75rem; }
.sensitive { color: var(--jf-color-warning); font-size: 0.75rem; }
strong .sensitive { margin-left: 6px; }
.rows { margin: 0; padding: 0; list-style: none; }
.rows li { display: flex; flex-wrap: wrap; align-items: flex-start; gap: var(--jf-space-1); padding: var(--jf-space-1-5) 0; }
.rows li + li { border-top: 1px solid var(--jf-color-border); }
.details { margin-bottom: var(--jf-space-1); padding: 0 var(--jf-space-1-5); border-radius: var(--jf-radius-md); background: var(--jf-color-ground); }
.answer { display: inline-flex; align-items: center; gap: 5px; flex: 0 0 3.75rem; font-weight: var(--jf-weight-semibold); color: var(--jf-color-text-muted); }
.answer.yes { color: var(--jf-color-success); }
.answer i { font-size: 0.85rem; }
.answer-text { flex: 1 1 10rem; min-width: 0; display: flex; flex-direction: column; }
.answer-text strong { font-weight: var(--jf-weight-semibold); }
.rows :deep(.p-button) { min-height: var(--jf-touch-target); }
</style>

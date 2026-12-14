<template>
  <div class="template-editor">
    <aside class="template-list" aria-label="Rollenvorlagen">
      <Button v-if="canCreate" label="Neue Rollenvorlage" icon="pi pi-plus" class="new" :disabled="store.saving" @click="startNew" />
      <p v-if="store.loading && !store.templates.length" role="status" class="muted">Vorlagen werden geladen …</p>
      <template v-for="group in groups" :key="group.title">
        <h3 class="list-title">{{ group.title }}</h3>
        <button
          v-for="template in group.items"
          :key="template.id"
          type="button"
          class="list-item"
          :class="{ active: template.id === store.selectedId && !store.creating }"
          :aria-current="template.id === store.selectedId && !store.creating ? 'true' : undefined"
          @click="choose(template.id)"
        >
          <strong>{{ template.name }}</strong>
          <small>{{ template.scope === 'organization' ? 'Ganze Organisation' : 'Je Abteilung' }}</small>
        </button>
      </template>
    </aside>

    <div class="template-main">
      <Message v-if="store.error" severity="error" :closable="false">{{ store.error }}</Message>

      <template v-if="store.draft">
        <section class="rights-card" aria-labelledby="template-title">
          <div class="head">
            <div>
              <p class="kicker">{{ kindLabel }}</p>
              <h2 id="template-title">{{ store.draft.name || 'Ohne Namen' }}</h2>
              <p class="muted">{{ usage }}</p>
            </div>
            <div v-if="!store.creating && store.comparison" class="head-actions">
              <Button v-if="canCreate" label="Kopieren" icon="pi pi-copy" severity="secondary" outlined :disabled="store.saving || archived || !store.comparison.group" @click="store.copy()" />
              <Button
                v-if="canEdit && store.comparison.expected_permissions"
                label="Auf Standard zurücksetzen"
                icon="pi pi-replay"
                severity="secondary"
                outlined
                :disabled="store.saving || archived"
                @click="store.resetToStandard()"
              />
              <Button v-if="canEdit" label="Archivieren" icon="pi pi-archive" severity="danger" outlined :disabled="store.saving || archived" @click="confirmArchive" />
            </div>
          </div>

          <div class="fields">
            <div class="field grow">
              <label for="template-name">Name</label>
              <InputText id="template-name" v-model="draftName" :disabled="locked" />
            </div>
            <fieldset class="field">
              <legend>Wird vergeben</legend>
              <div class="scope">
                <Button
                  label="je Abteilung"
                  :severity="store.draft.scope === 'department' ? undefined : 'secondary'"
                  :outlined="store.draft.scope !== 'department'"
                  :aria-pressed="store.draft.scope === 'department'"
                  :disabled="!store.creating"
                  @click="store.updateDraft({ scope: 'department' })"
                />
                <Button
                  label="für die ganze Organisation"
                  :severity="store.draft.scope === 'organization' ? undefined : 'secondary'"
                  :outlined="store.draft.scope !== 'organization'"
                  :aria-pressed="store.draft.scope === 'organization'"
                  :disabled="!store.creating"
                  @click="store.updateDraft({ scope: 'organization' })"
                />
              </div>
            </fieldset>
          </div>
          <div class="field">
            <label for="template-description">Beschreibung – erscheint bei der Zuweisung</label>
            <Textarea id="template-description" v-model="draftDescription" rows="2" auto-resize :disabled="locked" />
          </div>
          <label v-if="store.draft.scope === 'department'" class="check">
            <input v-model="draftDelegable" type="checkbox" :disabled="locked" />
            Abteilungsleitungen dürfen diese Rolle nach Freigabe in ihrer Abteilung vergeben
          </label>
          <div v-if="showDelegation" class="delegation" role="status">
            <span>{{ store.comparison?.delegation_approved ? 'Freigegeben: Abteilungsleitungen dürfen diese Rolle vergeben.' : 'Noch nicht freigegeben. Nach jeder Rechteänderung ist eine neue Freigabe nötig.' }}</span>
            <Button
              v-if="canApprove"
              :label="store.comparison?.delegation_approved ? 'Freigabe zurücknehmen' : 'Für Abteilungsleitungen freigeben'"
              severity="secondary"
              outlined
              size="small"
              :disabled="store.saving || store.dirty"
              @click="store.setDelegation(!store.comparison?.delegation_approved)"
            />
          </div>
          <div class="chips" role="status">
            <span class="chip">{{ countLabel }}</span>
            <span v-if="sensitiveCount" class="chip danger">{{ sensitiveCount }} davon sensibel</span>
          </div>
        </section>

        <section class="rights-card" aria-labelledby="template-rights">
          <div>
            <h2 id="template-rights">Rechte dieser Vorlage</h2>
            <p class="muted">Häkchen setzen wie bisher. Ein Klick auf ein Recht erklärt rechts, was es genau erlaubt.</p>
          </div>
          <p v-if="catalog.loading" role="status" class="muted">Rechte werden geladen …</p>
          <Message v-else-if="catalog.error" severity="error" :closable="false">{{ catalog.error }}</Message>
          <div v-else class="rights-layout">
            <PermissionMatrix
              v-model:selected="draftPermissions"
              class="matrix"
              :areas="catalog.catalog?.areas ?? []"
              :index="catalog.index"
              :saved="store.saved?.permissions ?? []"
              :focus="focus"
              :readonly="locked"
              :hidden="[ORGANIZATION_SCOPE]"
              id-prefix="template"
              :initially-open="['members', 'service']"
              @focus="focus = $event"
            />
            <PermissionExplanation
              class="explain"
              :entry="focus ? catalog.index.get(focus) ?? null : null"
              :index="catalog.index"
              :granted="focus ? store.draft.permissions.includes(focus) : null"
              :scope="scopeText"
              granted-text="In dieser Vorlage erlaubt"
              not-granted-text="In dieser Vorlage nicht erlaubt"
            />
          </div>

          <PendingChangesBar
            v-if="store.dirty"
            :title="changeTitle"
            :items="changes"
            :saving="store.saving"
            :disabled="!store.draft.name.trim()"
            @save="save"
            @discard="store.discard()"
          />
        </section>
      </template>
      <p v-else-if="!store.loading" class="muted">Keine Rollenvorlage ausgewählt.</p>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import Button from 'primevue/button'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import Textarea from 'primevue/textarea'
import { useConfirm } from 'primevue/useconfirm'
import { useToast } from 'primevue/usetoast'
import PendingChangesBar from '@/components/rights/molecules/PendingChangesBar.vue'
import PermissionExplanation from '@/components/rights/molecules/PermissionExplanation.vue'
import PermissionMatrix from '@/components/rights/molecules/PermissionMatrix.vue'
import { useAuthStore } from '@/stores/auth'
import { usePermissionCatalogStore } from '@/stores/permissionCatalog'
import { useRoleTemplatesStore } from '@/stores/roleTemplates'
import { diffRights } from '@/utils/permissionMatrix'

const ORGANIZATION_SCOPE = 'departments.can_access_all_departments'

const store = useRoleTemplatesStore()
const catalog = usePermissionCatalogStore()
const auth = useAuthStore()
const confirm = useConfirm()
const toast = useToast()
const focus = ref<string | null>(null)

const canEdit = computed(() => auth.hasPerm('departments.change_roletemplate') && auth.hasPerm('auth.change_group'))
const canCreate = computed(() => auth.hasPerm('departments.add_roletemplate') && auth.hasPerm('auth.add_group'))
const canApprove = computed(() => auth.hasPerm('departments.change_roletemplate') && auth.hasPerm('departments.can_assign_roles'))

const draftName = computed({ get: () => store.draft?.name ?? '', set: (name: string) => store.updateDraft({ name }) })
const draftDescription = computed({ get: () => store.draft?.description ?? '', set: (description: string) => store.updateDraft({ description }) })
const draftDelegable = computed({ get: () => Boolean(store.draft?.is_delegable), set: (value: boolean) => store.updateDraft({ is_delegable: value }) })
const draftPermissions = computed({ get: () => store.draft?.permissions ?? [], set: (permissions: string[]) => store.updateDraft({ permissions }) })

const archived = computed(() => Boolean(store.comparison?.is_archived))
const locked = computed(() => store.saving || (!store.creating && (!canEdit.value || archived.value)))

const groups = computed(() => [
  { title: 'Standardvorlagen', items: store.templates.filter(row => row.is_standard && !row.is_archived) },
  { title: 'Eigene Vorlagen', items: store.templates.filter(row => !row.is_standard && !row.is_archived) },
  { title: 'Archiviert', items: store.templates.filter(row => row.is_archived) },
].filter(group => group.items.length))

const affectedUsers = computed(() => {
  const counts = store.comparison?.assignment_counts
  return counts ? counts.global_users + counts.department_roles : 0
})

const kindLabel = computed(() => {
  if (store.creating) return 'Neue Rollenvorlage'
  if (archived.value) return 'Archiviert · nicht mehr zuweisbar'
  return store.comparison?.is_standard ? 'Standardvorlage · anpassbar' : 'Eigene Vorlage'
})

const usage = computed(() => {
  if (store.creating) return 'Wird nach dem Speichern zuweisbar.'
  if (!affectedUsers.value) return 'Noch niemandem zugewiesen.'
  return `${affectedUsers.value} Zuweisungen – Änderungen wirken nach dem Speichern sofort für alle.`
})

const scopeText = computed(() => store.draft?.scope === 'organization'
  ? 'In allen Abteilungen und bei zentralen Daten der Organisation.'
  : 'Nur in der Abteilung, in der jemand diese Rolle hat.')

const visibleRights = computed(() => (store.draft?.permissions ?? []).filter(name => name !== ORGANIZATION_SCOPE))
const countLabel = computed(() => `${visibleRights.value.length} ${visibleRights.value.length === 1 ? 'Recht' : 'Rechte'} gesetzt`)
const sensitiveCount = computed(() => visibleRights.value.filter(name => catalog.index.get(name)?.right.sensitive).length)
const showDelegation = computed(() => !store.creating && store.comparison?.scope === 'department' && store.comparison?.is_delegable)

const changes = computed(() => {
  if (!store.draft || !store.saved) return []
  if (store.creating) return [`Neue Vorlage mit ${countLabel.value.replace(" gesetzt", "")}`]
  const list: string[] = []
  if (store.draft.name !== store.saved.name) list.push(`Name: ${store.draft.name}`)
  if (store.draft.description !== store.saved.description) list.push('Beschreibung geändert')
  if (store.draft.is_delegable !== store.saved.is_delegable) list.push(store.draft.is_delegable ? 'Weitergabe durch Abteilungsleitungen vorbereitet' : 'Weitergabe durch Abteilungsleitungen aus')
  const diff = diffRights(store.saved.permissions, store.draft.permissions)
  list.push(...diff.added.map(name => `+ ${catalog.title(name)}`), ...diff.removed.map(name => `− ${catalog.title(name)}`))
  return list
})

const changeTitle = computed(() => {
  if (store.creating) return 'Neue Rollenvorlage, noch nicht gespeichert'
  const count = changes.value.length
  const base = `${count} ungespeicherte ${count === 1 ? 'Änderung' : 'Änderungen'}`
  return affectedUsers.value ? `${base} · betrifft ${affectedUsers.value} Zuweisungen` : base
})

function choose(id: number) {
  if (store.dirty) {
    confirm.require({
      header: 'Änderungen verwerfen?',
      message: 'Die ungespeicherten Änderungen an dieser Rollenvorlage gehen verloren.',
      acceptLabel: 'Verwerfen',
      rejectLabel: 'Zurück',
      accept: () => { focus.value = null; void store.select(id) },
    })
    return
  }
  focus.value = null
  void store.select(id)
}

function startNew() {
  focus.value = null
  store.startNew()
}

async function save() {
  const creating = store.creating
  if (await store.save()) {
    toast.add({ severity: 'success', summary: creating ? 'Rollenvorlage angelegt' : 'Rollenvorlage gespeichert', life: 3000 })
  }
}

function confirmArchive() {
  confirm.require({
    header: 'Rollenvorlage archivieren',
    message: 'Archivierte Vorlagen lassen sich nicht mehr zuweisen. Bestehende Zuweisungen bleiben wirksam, bis du sie entfernst.',
    acceptLabel: 'Archivieren',
    rejectLabel: 'Abbrechen',
    acceptClass: 'p-button-danger',
    accept: async () => {
      if (await store.archive()) toast.add({ severity: 'success', summary: 'Rollenvorlage archiviert', life: 3000 })
    },
  })
}

onMounted(() => {
  void catalog.load()
  void store.load()
})
</script>

<style scoped>
.template-editor { display: flex; flex-wrap: wrap; gap: var(--jf-space-3); align-items: flex-start; }
.template-list { flex: 1 1 12rem; max-width: 13rem; display: flex; flex-direction: column; gap: var(--jf-space-0-5); padding: var(--jf-space-2); border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-lg); background: var(--jf-color-card); }
.new { margin-bottom: var(--jf-space-1); }
.list-title { margin: var(--jf-space-1-5) 0 var(--jf-space-0-5); font-size: var(--jf-text-xs); letter-spacing: 0.06em; text-transform: uppercase; color: var(--jf-color-text-muted); }
.list-item { display: flex; flex-direction: column; padding: var(--jf-space-1) var(--jf-space-1-5); border: 1px solid transparent; border-radius: var(--jf-radius-md); background: transparent; color: inherit; font: inherit; text-align: left; cursor: pointer; }
.list-item strong { font-size: var(--jf-text-sm); overflow-wrap: break-word; hyphens: auto; }
.list-item small { color: var(--jf-color-text-muted); }
.list-item.active { border-color: var(--jf-color-primary); background: var(--jf-color-selected); color: var(--jf-color-selected-text); }
.list-item:focus-visible { outline: var(--jf-focus-ring); }
.template-main { flex: 999 1 40rem; min-width: 0; display: flex; flex-direction: column; gap: var(--jf-space-3); }
.rights-card { display: flex; flex-direction: column; gap: var(--jf-space-2); padding: var(--jf-space-3); border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-lg); background: var(--jf-color-card); box-shadow: var(--jf-shadow-sm); }
.head { display: flex; flex-wrap: wrap; gap: var(--jf-space-2); justify-content: space-between; }
.head h2, .rights-card h2 { margin: 0; font-size: var(--jf-text-xl); }
.head-actions { display: flex; flex-wrap: wrap; gap: var(--jf-space-1); align-items: flex-start; }
.kicker { margin: 0; font-size: var(--jf-text-xs); font-weight: var(--jf-weight-bold); letter-spacing: 0.06em; text-transform: uppercase; color: var(--jf-color-text-muted); }
.muted { margin: var(--jf-space-0-5) 0 0; color: var(--jf-color-text-muted); }
.fields { display: flex; flex-wrap: wrap; gap: var(--jf-space-2); }
.field { display: flex; flex-direction: column; gap: var(--jf-space-0-5); border: 0; margin: 0; padding: 0; }
.field.grow { flex: 1 1 16rem; }
.field label, .field legend { font-size: var(--jf-text-sm); font-weight: var(--jf-weight-semibold); color: var(--jf-color-text-muted); padding: 0; }
.scope { display: flex; flex-wrap: wrap; gap: var(--jf-space-1); }
.check { display: flex; gap: var(--jf-space-1); align-items: center; min-height: var(--jf-touch-target); }
.check input { width: 1.2rem; height: 1.2rem; }
.delegation { display: flex; flex-wrap: wrap; gap: var(--jf-space-2); align-items: center; padding: var(--jf-space-1-5) var(--jf-space-2); border-radius: var(--jf-radius-md); background: var(--jf-color-info-surface); }
.chips { display: flex; flex-wrap: wrap; gap: var(--jf-space-1); }
.chip { padding: var(--jf-space-0-5) var(--jf-space-1-5); border-radius: 999px; background: var(--jf-color-info-surface); color: var(--jf-color-info); font-weight: var(--jf-weight-semibold); font-size: var(--jf-text-sm); }
.chip.danger { background: var(--jf-color-danger-surface); color: var(--jf-color-danger); }
.rights-layout { display: flex; flex-wrap: wrap; gap: var(--jf-space-3); align-items: flex-start; }
.matrix { flex: 3 1 34rem; min-width: 0; }
.explain { flex: 1 1 13rem; position: sticky; top: var(--jf-space-2); }
</style>

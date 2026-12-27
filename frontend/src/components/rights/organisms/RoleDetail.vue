<template>
  <div v-if="store.draft" class="role-detail">
    <OverviewHeader :title="store.creating ? 'Neue Rolle' : store.saved?.name ?? ''" :subtitle="store.creating ? 'Lege fest, wie sie heißt und was sie erlaubt.' : store.saved?.description">
      <template v-if="!store.creating" #meta>
        <StatusBadge :label="store.draft.scope === 'organization' ? 'Gilt überall' : 'Gilt je Abteilung'" :icon="store.draft.scope === 'organization' ? 'pi pi-building' : 'pi pi-sitemap'" />
        <StatusBadge v-if="archived" label="Archiviert" severity="warning" icon="pi pi-box" />
        <span v-else-if="store.comparison?.is_standard">Wird mitgeliefert, lässt sich anpassen</span>
      </template>
      <template v-if="menu.length" #actions>
        <Button label="Mehr" icon="pi pi-ellipsis-h" severity="secondary" outlined aria-haspopup="menu" :disabled="store.saving" @click="menuRef?.toggle($event)" />
        <Menu ref="menuRef" :model="menu" popup />
      </template>
    </OverviewHeader>

    <SettingsCard v-if="!store.creating" :title="holdersTitle" :description="holders?.length ? 'Änderungen wirken nach dem Speichern sofort für alle.' : ''">
      <div v-if="holders?.length" class="holders">
        <router-link v-for="person in holders" :key="person.id" :to="`/settings/people/${person.id}`" class="holder">
          <InitialsBadge :name="person.name" /><span><strong>{{ person.name }}</strong><small v-if="person.places">{{ person.places }}</small></span>
        </router-link>
      </div>
    </SettingsCard>

    <SettingsCard title="Was die Rolle erlaubt" :description="summary">
      <template v-if="canReset" #actions>
        <Button label="Auf Standard zurücksetzen" icon="pi pi-replay" severity="secondary" text @click="store.resetToStandard()" />
      </template>
      <StateView v-if="catalog.loading && !catalog.catalog" kind="loading" title="Rechte werden geladen …" />
      <Message v-else-if="catalog.error" severity="error" :closable="false">{{ catalog.error }}</Message>
      <PermissionMatrix
        v-else
        :key="store.selectedId ?? 'neu'"
        v-model:selected="permissions"
        :areas="catalog.catalog?.areas ?? []"
        :index="catalog.index"
        :saved="store.saved?.permissions ?? []"
        :readonly="locked"
        :hidden="[ORGANIZATION_SCOPE]"
        id-prefix="role"
      />
    </SettingsCard>

    <SettingsCard :title="store.creating ? 'Name und Geltung' : 'Name und Weitergabe'">
      <div>
        <SettingsRow label="Name" field-id="role-name" :required="store.creating">
          <InputText id="role-name" v-model="name" :disabled="locked" placeholder="z. B. Zeltlagerteam" fluid />
        </SettingsRow>
        <SettingsRow label="Beschreibung" field-id="role-description" help-text="Erscheint, wenn jemand die Rolle vergibt">
          <Textarea id="role-description" v-model="description" rows="2" auto-resize :disabled="locked" fluid />
        </SettingsRow>
        <SettingsRow v-if="store.creating" label="Wo gilt sie?" field-id="role-scope" help-text="Lässt sich später nicht mehr ändern">
          <SegmentedControl id="role-scope" v-model="scope" label="Wo gilt die Rolle?" :options="[{ value: 'department', label: 'Je Abteilung' }, { value: 'organization', label: 'Überall' }]" />
        </SettingsRow>
        <SettingsRow v-if="store.draft.scope === 'department'" label="Abteilungsleitungen dürfen sie vergeben" field-id="role-delegable" help-text="Nur in der eigenen Abteilung und erst nach einer Freigabe" compact>
          <ToggleSwitch v-model="delegable" input-id="role-delegable" :disabled="locked" />
        </SettingsRow>
      </div>
      <div v-if="showDelegation" class="delegation" role="status">
        <span>{{ store.comparison?.delegation_approved ? 'Freigegeben: Abteilungsleitungen dürfen diese Rolle vergeben.' : 'Noch nicht freigegeben. Nach jeder Änderung an den Rechten ist eine neue Freigabe nötig.' }}</span>
        <Button
          v-if="canApprove"
          :label="store.comparison?.delegation_approved ? 'Freigabe zurücknehmen' : 'Jetzt freigeben'"
          severity="secondary"
          outlined
          :disabled="store.saving || store.dirty"
          @click="store.setDelegation(!store.comparison?.delegation_approved)"
        />
      </div>
    </SettingsCard>
  </div>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import Button from 'primevue/button'
import InputText from 'primevue/inputtext'
import Menu from 'primevue/menu'
import type { MenuItem } from 'primevue/menuitem'
import Message from 'primevue/message'
import Textarea from 'primevue/textarea'
import ToggleSwitch from 'primevue/toggleswitch'
import { useConfirm } from 'primevue/useconfirm'
import { useToast } from 'primevue/usetoast'
import InitialsBadge from '@/components/admin/atoms/InitialsBadge.vue'
import SegmentedControl from '@/components/common/SegmentedControl.vue'
import StateView from '@/components/common/StateView.vue'
import StatusBadge from '@/components/common/StatusBadge.vue'
import OverviewHeader from '@/components/layout/OverviewHeader.vue'
import PermissionMatrix from '@/components/rights/molecules/PermissionMatrix.vue'
import SettingsRow from '@/components/settings/atoms/SettingsRow.vue'
import SettingsCard from '@/components/settings/molecules/SettingsCard.vue'
import { useSettingsChanges } from '@/composables/useSettingsForms'
import { useAdminStore } from '@/stores/admin'
import { useAuthStore } from '@/stores/auth'
import { usePermissionCatalogStore } from '@/stores/permissionCatalog'
import { useRoleTemplatesStore, type TemplateScope } from '@/stores/roleTemplates'
import { diffRights } from '@/utils/permissionMatrix'

/** One role: who has it, what it allows, name and delegation. */

const ORGANIZATION_SCOPE = 'departments.can_access_all_departments'

const store = useRoleTemplatesStore()
const catalog = usePermissionCatalogStore()
const admin = useAdminStore()
const auth = useAuthStore()
const confirm = useConfirm()
const toast = useToast()
const menuRef = ref<InstanceType<typeof Menu> | null>(null)

const canEdit = computed(() => auth.hasPerm('departments.change_roletemplate') && auth.hasPerm('auth.change_group'))
const canCreate = computed(() => auth.hasPerm('departments.add_roletemplate') && auth.hasPerm('auth.add_group'))
const canApprove = computed(() => auth.hasPerm('departments.change_roletemplate') && auth.hasPerm('departments.can_assign_roles'))

const name = computed({ get: () => store.draft?.name ?? '', set: (value: string) => store.updateDraft({ name: value }) })
const description = computed({ get: () => store.draft?.description ?? '', set: (value: string) => store.updateDraft({ description: value }) })
const scope = computed({ get: () => store.draft?.scope ?? 'department', set: (value: TemplateScope) => store.updateDraft({ scope: value }) })
const delegable = computed({ get: () => Boolean(store.draft?.is_delegable), set: (value: boolean) => store.updateDraft({ is_delegable: value }) })
const permissions = computed({ get: () => store.draft?.permissions ?? [], set: (value: string[]) => store.updateDraft({ permissions: value }) })

const archived = computed(() => Boolean(store.comparison?.is_archived))
const locked = computed(() => store.saving || (!store.creating && (!canEdit.value || archived.value)))

const affected = computed(() => {
  const counts = store.comparison?.assignment_counts
  return counts ? counts.global_users + counts.department_roles : 0
})

/** People with this role; null when this account may not see role assignments. */
const holders = computed(() => {
  if (!admin.users.some(user => Array.isArray(user.roles))) return null
  return admin.users.flatMap(user => {
    const roles = (user.roles ?? []).filter(role => role.template_id === store.selectedId)
    if (!roles.length) return []
    return [{ id: user.id, name: user.full_name || user.username, places: roles.map(role => role.department).filter(Boolean).join(', ') }]
  })
})
const holdersTitle = computed(() => {
  const count = holders.value?.length ?? affected.value
  if (!count) return 'Noch niemand hat diese Rolle'
  if (holders.value) return count === 1 ? '1 Person hat diese Rolle' : `${count} Personen haben diese Rolle`
  return count === 1 ? '1 Mal vergeben' : `${count} Mal vergeben`
})

const visibleRights = computed(() => permissions.value.filter(entry => entry !== ORGANIZATION_SCOPE))
const summary = computed(() => {
  const count = visibleRights.value.length
  if (!count) return 'Noch nichts'
  const sensitive = visibleRights.value.filter(entry => catalog.index.get(entry)?.right.sensitive).length
  const total = count === 1 ? '1 Recht' : `${count} Rechte`
  return sensitive ? `${total}, davon ${sensitive} für besonders geschützte Daten` : total
})
const showDelegation = computed(() => !store.creating && store.comparison?.scope === 'department' && store.comparison?.is_delegable)
const canReset = computed(() => {
  const standard = store.comparison?.expected_permissions
  if (!standard || locked.value) return false
  const diff = diffRights(permissions.value, standard)
  return diff.added.length + diff.removed.length > 0
})

const changes = computed(() => {
  if (!store.draft || !store.saved) return []
  const list: string[] = []
  if (store.draft.name !== store.saved.name) list.push(`Name: ${store.draft.name || 'fehlt noch'}`)
  if (store.draft.description !== store.saved.description) list.push('Beschreibung')
  if (store.draft.is_delegable !== store.saved.is_delegable) list.push(store.draft.is_delegable ? 'Weitergabe durch Abteilungsleitungen an' : 'Weitergabe durch Abteilungsleitungen aus')
  const diff = diffRights(store.saved.permissions, store.draft.permissions)
  list.push(...diff.added.map(entry => `+ ${catalog.title(entry)}`), ...diff.removed.map(entry => `− ${catalog.title(entry)}`))
  return list
})
const changeTitle = computed(() => {
  if (store.creating) return name.value.trim() ? 'Neue Rolle, noch nicht gespeichert' : 'Die Rolle braucht noch einen Namen'
  const count = changes.value.length
  const base = count === 1 ? '1 Änderung' : `${count} Änderungen`
  if (!affected.value) return base
  return `${base}, betrifft ${affected.value === 1 ? '1 Person' : `${affected.value} Zuweisungen`}`
})

async function save(): Promise<boolean> {
  const creating = store.creating
  if (!(await store.save())) return false
  toast.add({ severity: 'success', summary: creating ? 'Rolle angelegt' : 'Rolle gespeichert', life: 3000 })
  return true
}

useSettingsChanges({
  title: () => changeTitle.value,
  items: () => changes.value,
  dirty: () => store.dirty,
  saving: () => store.saving,
  blocked: () => !name.value.trim(),
  save,
  reset: () => store.discard(),
})

const menu = computed<MenuItem[]>(() => {
  if (store.creating || !store.comparison) return []
  const items: MenuItem[] = []
  if (canCreate.value && !archived.value && store.comparison.group) items.push({ label: 'Kopieren', icon: 'pi pi-copy', command: () => { void store.copy() } })
  if (canEdit.value && !archived.value) items.push({ label: 'Archivieren', icon: 'pi pi-box', command: confirmArchive })
  return items
})

function confirmArchive() {
  confirm.require({
    header: 'Rolle archivieren?',
    message: 'Archivierte Rollen lassen sich nicht mehr vergeben. Wer sie schon hat, behält sie, bis du sie entfernst.',
    acceptLabel: 'Archivieren',
    rejectLabel: 'Abbrechen',
    acceptClass: 'p-button-danger',
    accept: async () => {
      if (await store.archive()) toast.add({ severity: 'success', summary: 'Rolle archiviert', life: 3000 })
    },
  })
}
</script>

<style scoped>
.role-detail { display: flex; flex-direction: column; gap: var(--jf-space-2); min-width: 0; }
.holders { display: flex; flex-wrap: wrap; gap: var(--jf-space-1); }
.holder { display: inline-flex; align-items: center; gap: var(--jf-space-1); min-height: var(--jf-touch-target); padding: 4px var(--jf-space-1-5) 4px 4px; border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-lg); color: var(--jf-color-text); text-decoration: none; }
.holder:hover { background: var(--surface-hover); }
.holder:focus-visible { outline: var(--jf-focus-ring); outline-offset: 2px; }
.holder > span:last-child { display: flex; flex-direction: column; font-size: var(--jf-text-sm); }
.holder small { color: var(--jf-color-text-muted); font-size: var(--jf-text-xs); }
.delegation { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: var(--jf-space-1) var(--jf-space-2); padding: var(--jf-space-1-5); border-radius: var(--jf-radius-md); background: var(--jf-color-ground); font-size: var(--jf-text-sm); }
.delegation > span { flex: 1 1 14rem; }
</style>

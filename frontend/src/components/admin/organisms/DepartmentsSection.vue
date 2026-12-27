<template>
  <OverviewHeader
    v-if="split || !open"
    :eyebrow="isMobile ? undefined : 'Zugang'"
    :back-to="isMobile ? '/settings' : undefined"
    back-label="Einstellungen"
    title="Abteilungen"
    subtitle="Abteilungen und ihre Teams"
  >
    <template v-if="managesDepartments" #actions><Button label="Neue Abteilung" icon="pi pi-plus" @click="edit(null)" /></template>
  </OverviewHeader>
  <PageBackLink v-else to="/settings/departments" label="Abteilungen" />

  <Message v-if="departments.error || teams.error" severity="error" :closable="false">{{ departments.error || teams.error }}</Message>
  <MasterDetail :open="open" :split="split" list-label="Abteilungen">
    <template #list>
      <StateView v-if="departments.loading && !departments.departments.length" kind="loading" title="Abteilungen werden geladen …" />
      <EntryList v-else :entries="entries" :active-key="departmentParam" empty-text="Noch keine Abteilung." />
    </template>
    <template #detail>
      <template v-if="department">
        <OverviewHeader :title="department.name" :subtitle="details">
          <template #leading><span class="color" :style="{ backgroundColor: department.color }" aria-hidden="true" /></template>
          <template v-if="!department.is_active" #badge><StatusBadge label="Inaktiv" /></template>
          <template #actions>
            <Button v-if="managesDepartments" label="Bearbeiten" icon="pi pi-pencil" severity="secondary" outlined @click="edit(department)" />
            <Button v-if="managesDepartments" label="Löschen" icon="pi pi-trash" severity="danger" text :disabled="teams.saving" @click="confirmDelete(department)" />
          </template>
        </OverviewHeader>

        <SettingsCard title="Team" :description="teamText">
          <template v-if="mayAdd" #actions><Button label="Person hinzufügen" icon="pi pi-user-plus" @click="startAdding" /></template>
          <StateView v-if="teams.loading && !teams.members.length" kind="loading" title="Team wird geladen …" />
          <ul v-else-if="team.length" class="team">
            <li v-for="member in team" :key="member.id">
              <router-link :to="`/settings/people/${member.userId}`" class="member">
                <InitialsBadge :name="member.name" />
                <span><strong>{{ member.name }}</strong><small v-if="member.roles">{{ member.roles }}</small></span>
              </router-link>
              <StatusBadge v-if="!member.roles" label="Ohne Rolle" severity="warning" />
              <span v-if="member.userId !== auth.user?.id" class="member-actions">
                <Button v-if="mayAssign" label="Rollen" severity="secondary" text :aria-label="`Rollen von ${member.name} ändern`" :disabled="opening" @click="openRoles(member.userId, member.name)" />
                <Button v-if="mayRemove" icon="pi pi-times" severity="secondary" text :aria-label="`${member.name} aus der Abteilung entfernen`" :disabled="teams.saving" @click="confirmRemove(member)" />
              </span>
            </li>
          </ul>
          <p v-else class="muted">Noch niemand gehört zu dieser Abteilung.</p>
        </SettingsCard>
        <RolePickerDialog v-model:visible="rolesOpen" :person-name="rolesOf" :place-key="departmentParam" @saved="refresh" />
      </template>
      <StateView v-else-if="departmentParam && !departments.loading" kind="empty" title="Diese Abteilung gibt es nicht" message="Vielleicht wurde sie gelöscht." />
      <StateView v-else-if="!departmentParam" kind="empty" title="Abteilung auswählen" message="Rechts siehst du dann, wer dazugehört und welche Rolle jemand dort hat." />
    </template>
  </MasterDetail>

  <Dialog v-model:visible="addOpen" modal header="Person hinzufügen" :draggable="false" :style="{ width: 'min(28rem, 94vw)' }">
    <div class="form">
      <label for="team-person">Wer kommt dazu?</label>
      <Select v-model="addId" label-id="team-person" :options="candidates" option-label="name" option-value="id" filter filter-placeholder="Suchen …" placeholder="Person auswählen" aria-label="Wer kommt dazu?" fluid />
      <small class="muted">{{ mayAssign ? 'Danach gibst du ihr hier eine Rolle.' : 'Rechte bekommt sie erst mit einer Rolle.' }}</small>
      <Message v-if="teams.error" severity="error" :closable="false">{{ teams.error }}</Message>
    </div>
    <template #footer>
      <Button label="Abbrechen" severity="secondary" outlined @click="addOpen = false" />
      <Button label="Hinzufügen" icon="pi pi-check" :disabled="!addId" :loading="teams.saving" @click="add" />
    </template>
  </Dialog>

  <Dialog v-model:visible="editOpen" modal :header="editing ? 'Abteilung bearbeiten' : 'Neue Abteilung'" :draggable="false" :style="{ width: 'min(34rem, 94vw)' }">
    <form id="department-form" class="form" @submit.prevent="save">
      <SettingsRow label="Name" field-id="department-name" required><InputText id="department-name" v-model="form.name" required fluid /></SettingsRow>
      <SettingsRow label="Kürzel" field-id="department-code" help-text="Kurz und eindeutig, z. B. NORD" required><InputText id="department-code" v-model="form.code" required maxlength="10" fluid /></SettingsRow>
      <SettingsRow label="Farbe" field-id="department-color" compact><input id="department-color" v-model="form.color" type="color" class="color-input" /></SettingsRow>
      <SettingsRow label="Beschreibung" field-id="department-description"><Textarea id="department-description" v-model="form.description" rows="2" auto-resize fluid /></SettingsRow>
      <SettingsRow label="Adresse" field-id="department-address"><InputText id="department-address" v-model="form.address" fluid /></SettingsRow>
      <SettingsRow label="Telefon" field-id="department-phone"><InputText id="department-phone" v-model="form.phone" type="tel" fluid /></SettingsRow>
      <SettingsRow label="Aktiv" field-id="department-active" help-text="Inaktive Abteilungen lassen sich nicht mehr auswählen" compact><ToggleSwitch v-model="form.is_active" input-id="department-active" /></SettingsRow>
      <Message v-if="teams.error" severity="error" :closable="false">{{ teams.error }}</Message>
    </form>
    <template #footer>
      <Button label="Abbrechen" severity="secondary" outlined @click="editOpen = false" />
      <Button label="Speichern" icon="pi pi-check" type="submit" form="department-form" :loading="teams.saving" />
    </template>
  </Dialog>
</template>

<script setup lang="ts">
import { computed, onMounted, onUnmounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import Button from 'primevue/button'
import Dialog from 'primevue/dialog'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import Select from 'primevue/select'
import Textarea from 'primevue/textarea'
import ToggleSwitch from 'primevue/toggleswitch'
import { useConfirm } from 'primevue/useconfirm'
import { useToast } from 'primevue/usetoast'
import InitialsBadge from '@/components/admin/atoms/InitialsBadge.vue'
import StateView from '@/components/common/StateView.vue'
import StatusBadge from '@/components/common/StatusBadge.vue'
import OverviewHeader from '@/components/layout/OverviewHeader.vue'
import PageBackLink from '@/components/layout/PageBackLink.vue'
import RolePickerDialog from '@/components/rights/molecules/RolePickerDialog.vue'
import SettingsRow from '@/components/settings/atoms/SettingsRow.vue'
import EntryList, { type ListEntry } from '@/components/settings/molecules/EntryList.vue'
import MasterDetail from '@/components/settings/molecules/MasterDetail.vue'
import SettingsCard from '@/components/settings/molecules/SettingsCard.vue'
import { useMobile } from '@/composables/useMobile'
import { useAdminStore } from '@/stores/admin'
import { useAuthStore } from '@/stores/auth'
import { useDepartmentsStore } from '@/stores/departments'
import { EMPTY_DEPARTMENT, useDepartmentTeamsStore } from '@/stores/departmentTeams'
import { usePermissionCatalogStore } from '@/stores/permissionCatalog'
import { useUserRightsStore } from '@/stores/userRights'
import type { Department } from '@/types/departments'

/** Departments with their teams; roles are given with the same dialog as on the person page. */
interface TeamMember { id: number; userId: number; name: string; roles: string }

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()
const admin = useAdminStore()
const departments = useDepartmentsStore()
const teams = useDepartmentTeamsStore()
const rights = useUserRightsStore()
const catalog = usePermissionCatalogStore()
const confirm = useConfirm()
const toast = useToast()
const { isMobile } = useMobile(1024)
const { isMobile: narrow } = useMobile(900)

const split = computed(() => !narrow.value)
const departmentParam = computed(() => String(route.params.departmentId ?? ''))
const open = computed(() => departmentParam.value !== '')
const department = computed(() => departments.departments.find(entry => String(entry.id) === departmentParam.value) ?? null)
/** What the server asks for when departments are created, changed or deleted. */
const managesDepartments = computed(() => auth.hasPerm('departments.can_manage_all_departments'))
const mayAdd = computed(() => auth.hasPerm('departments.add_userdepartmentrole'))
const mayRemove = computed(() => auth.hasPerm('departments.delete_userdepartmentrole'))
const mayAssign = computed(() => auth.hasPerm('departments.can_assign_roles') || auth.hasPerm('departments.can_delegate_roles'))

const details = computed(() => [department.value?.code, department.value?.address, department.value?.phone].filter(Boolean).join(' · '))
const entries = computed<ListEntry[]>(() => departments.departments.map(entry => {
  const people = admin.users.filter(user => user.roles?.some(role => role.department_id === entry.id)).length
  return {
    key: String(entry.id),
    to: `/settings/departments/${entry.id}`,
    title: entry.name,
    subtitle: people ? `${people === 1 ? '1 Person' : `${people} Personen`} mit Rolle` : entry.description || entry.code,
    icon: 'pi pi-sitemap',
    badge: entry.is_active ? undefined : { label: 'Inaktiv', severity: 'neutral' },
  }
}))

const team = computed<TeamMember[]>(() => teams.members.map(member => {
  const user = admin.users.find(entry => entry.id === member.user)
  // The list of people knows the role names; without that right the assignment itself has to do.
  const names = user?.roles?.filter(role => role.department_id === member.department.id).map(role => role.name) ?? member.groups.map(group => group.name)
  return { id: member.id, userId: member.user, name: user?.full_name || member.username, roles: names.join(', ') }
}).sort((a, b) => a.name.localeCompare(b.name, 'de')))
const teamText = computed(() => (team.value.length ? 'Rollen gelten nur in dieser Abteilung. Wer überall arbeitet, steht hier nicht.' : ''))

const candidates = computed(() => {
  const present = new Set(teams.members.map(member => member.user))
  return admin.users
    .filter(user => user.is_active && !present.has(user.id) && user.id !== auth.user?.id)
    .map(user => ({ id: user.id, name: user.full_name || user.username }))
    .sort((a, b) => a.name.localeCompare(b.name, 'de'))
})

async function refresh() {
  await Promise.all([admin.fetchAllUsers(), department.value ? teams.loadTeam(department.value.id) : undefined])
}

// ── Team ─────────────────────────────────────────────────────────────────────

const rolesOpen = ref(false)
const rolesOf = ref('')
const opening = ref(false)

async function openRoles(userId: number, name: string) {
  opening.value = true
  rolesOf.value = name
  void catalog.load()
  await rights.load(userId)
  opening.value = false
  if (rights.error) {
    toast.add({ severity: 'error', summary: 'Rollen nicht geladen', detail: rights.error, life: 6000 })
    return
  }
  rolesOpen.value = true
}

const addOpen = ref(false)
const addId = ref<number | null>(null)

function startAdding() {
  addId.value = null
  teams.error = null
  addOpen.value = true
}

async function add() {
  const userId = addId.value
  if (!userId || !(await teams.addMember(userId))) return
  addOpen.value = false
  if (!mayAssign.value) return
  await openRoles(userId, candidateName(userId))
}

function candidateName(userId: number) {
  const user = admin.users.find(entry => entry.id === userId)
  return user?.full_name || user?.username || 'diese Person'
}

function confirmRemove(member: TeamMember) {
  confirm.require({
    header: 'Aus der Abteilung entfernen?',
    message: `${member.name} verliert die Rollen in ${department.value?.name ?? 'dieser Abteilung'}. Das Konto bleibt bestehen.`,
    acceptLabel: 'Entfernen',
    rejectLabel: 'Abbrechen',
    acceptProps: { severity: 'danger' },
    accept: async () => {
      if (!(await teams.removeMember(member.id))) return
      toast.add({ severity: 'success', summary: `${member.name} entfernt`, life: 3000 })
      await admin.fetchAllUsers()
    },
  })
}

// ── Department ───────────────────────────────────────────────────────────────

const editOpen = ref(false)
const editing = ref<Department | null>(null)
const form = reactive({ ...EMPTY_DEPARTMENT })

function edit(entry: Department | null) {
  editing.value = entry
  teams.error = null
  Object.assign(form, EMPTY_DEPARTMENT)
  if (entry) {
    const { name, code, color, description, address, phone, is_active } = entry
    Object.assign(form, { name, code, color, description, address, phone, is_active })
  }
  editOpen.value = true
}

async function save() {
  const isNew = !editing.value
  const id = await teams.saveDepartment(editing.value?.id ?? null, { ...form })
  if (id === null) return
  editOpen.value = false
  toast.add({ severity: 'success', summary: 'Abteilung gespeichert', life: 3000 })
  if (isNew) await router.push(`/settings/departments/${id}`)
}

function confirmDelete(entry: Department) {
  confirm.require({
    header: 'Abteilung löschen?',
    message: `„${entry.name}“ wird endgültig gelöscht. Wenn sie nur nicht mehr gebraucht wird, setze sie besser auf inaktiv.`,
    icon: 'pi pi-trash',
    acceptLabel: 'Löschen',
    rejectLabel: 'Abbrechen',
    acceptProps: { severity: 'danger' },
    accept: async () => {
      if (!(await teams.removeDepartment(entry.id))) return
      toast.add({ severity: 'success', summary: 'Abteilung gelöscht', life: 3000 })
      await router.replace('/settings/departments')
    },
  })
}

watch(() => department.value?.id, (id) => { if (id) void teams.loadTeam(id) }, { immediate: true })
onMounted(() => {
  void departments.fetchDepartments()
  void admin.fetchAllUsers().catch(() => undefined)
})
onUnmounted(() => rights.clear())
</script>

<style scoped>
.color { display: block; width: 3.5rem; height: 3.5rem; border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-lg); }
.muted, small { margin: 0; color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); }
.team { margin: 0; padding: 0; list-style: none; }
.team li { display: flex; flex-wrap: wrap; align-items: center; gap: 0 var(--jf-space-1); padding: var(--jf-space-0-5) 0; border-top: 1px solid var(--jf-color-border); }
.member { flex: 1 1 12rem; min-width: 0; display: flex; align-items: center; gap: var(--jf-space-1-5); min-height: 3.5rem; color: var(--jf-color-text); text-decoration: none; }
.member:focus-visible { outline: var(--jf-focus-ring); outline-offset: 2px; }
.member > span:last-child { min-width: 0; display: flex; flex-direction: column; }
.member strong { font-weight: var(--jf-weight-semibold); }
.member-actions { display: inline-flex; }
.member-actions :deep(.p-button) { min-width: var(--jf-touch-target); min-height: var(--jf-touch-target); }
.form { display: flex; flex-direction: column; gap: var(--jf-space-1); }
.color-input { width: 4rem; height: var(--jf-touch-target); padding: 2px; border: 1px solid var(--p-form-field-border-color); border-radius: var(--jf-radius-md); background: transparent; cursor: pointer; }
</style>

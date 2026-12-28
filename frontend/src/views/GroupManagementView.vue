<template>
  <AppPage class="group-mgmt">
    <OverviewHeader title="Gruppen" :subtitle="subtitle">
      <template #actions>
        <Button label="Gruppe anlegen" icon="pi pi-plus" :disabled="loadState !== null" @click="openCreateDialog" />
      </template>
    </OverviewHeader>

    <div v-if="rules.length" class="board-rules">
      <StatusBadge
        v-for="rule in rules"
        :key="rule.key"
        :label="rule.label"
        :severity="rule.multiple ? 'info' : 'neutral'"
        :icon="rule.multiple ? 'pi pi-clone' : 'pi pi-stop'"
      />
      <RouterLink v-if="canChangePolicy" to="/settings/member" class="board-rules__link">Einstellung ändern</RouterLink>
    </div>

    <div class="board-toolbar">
      <IconField class="board-search">
        <InputIcon class="pi pi-search" />
        <InputText
          v-model="searchQuery"
          placeholder="Mitglieder suchen …"
          aria-label="Mitglieder in Gruppen suchen"
          class="w-full"
          @input="onSearchInput"
        />
      </IconField>
      <p v-if="canEdit && hint === 'mixed'" class="board-hint">
        Ziehen fügt hinzu, wo mehrere Gruppen erlaubt sind, sonst verschiebt es.
        <kbd>Shift</kbd> + Ziehen verschiebt immer.
      </p>
      <p v-else-if="canEdit && hint === 'multiple'" class="board-hint">
        Ziehen fügt hinzu, <kbd>Shift</kbd> + Ziehen verschiebt, ✕ entfernt aus dieser Gruppe.
      </p>
      <p v-else-if="canEdit" class="board-hint">Mitglieder per Ziehen oder über das Menü der Karte zuordnen.</p>
    </div>

    <StateView v-if="loadState === 'loading'" kind="loading" title="Gruppen werden geladen …" />
    <StateView
      v-else-if="loadState"
      :kind="loadState"
      :title="loadState === 'forbidden' ? 'Keine Berechtigung für Gruppen' : 'Gruppen konnten nicht geladen werden'"
      :retry="loadState !== 'forbidden'"
      @retry="load"
    />

    <!-- Board -->
    <div
      v-else
      class="group-board"
      @dragover.prevent="onBoardDragOver"
      @dragend="onDragEnd"
    >
      <!-- "Ohne Gruppe" column -->
      <div
        class="group-column unassigned-column"
        :class="{ 'drop-target': dragOverId === UNASSIGNED_KEY }"
        @dragover.prevent="dragOverId = UNASSIGNED_KEY"
        @drop.prevent="onDrop(null, $event)"
      >
        <div class="column-header">
          <div class="column-title-row">
            <h2 class="column-name">
              <i class="pi pi-user-minus column-icon" aria-hidden="true"></i>
              Ohne Gruppe
            </h2>
            <span class="column-count" :aria-label="memberCountLabel(filteredUnassigned.length)">{{ filteredUnassigned.length }}</span>
          </div>
        </div>

        <div class="column-body">
          <TransitionGroup name="card-list" tag="div" class="card-list">
            <MemberGroupCard
              v-for="member in filteredUnassigned"
              :key="member.id"
              :member="member"
              :groups="store.groups"
              :current-group-id="null"
              :department-names="departmentNames"
              :can-edit="canEdit"
              :is-dragging="draggingMemberId === member.id"
              @dragstart="onDragStart(member, null)"
              @dragend="onDragEnd"
              @toggle="toggleGroup(member, $event)"
              @clear="clearDepartment(member, $event)"
            />
          </TransitionGroup>
          <div
            v-if="filteredUnassigned.length === 0"
            class="empty-state"
          >
            <i
              :class="[
                'empty-icon pi',
                searchQuery ? 'pi-search' : 'pi-check-circle',
              ]"
            ></i>
            <span>{{ searchQuery ? 'Keine Ergebnisse' : 'Alle Mitglieder zugewiesen' }}</span>
          </div>
        </div>
      </div>

      <!-- One column per group -->
      <div
        v-for="group in store.groups"
        :key="group.id"
        class="group-column"
        :class="{ 'drop-target': dragOverId === String(group.id), 'linked-column': linkedGroupId === group.id }"
        :data-entry="group.id"
        :aria-current="linkedGroupId === group.id || undefined"
        @dragover.prevent="dragOverId = String(group.id)"
        @drop.prevent="onDrop(group.id, $event)"
      >
        <div class="column-header">
          <div class="column-title-row">
            <!-- View mode -->
            <template v-if="renamingId !== group.id">
              <h2 class="column-name">
                <i class="pi pi-tag column-icon" aria-hidden="true"></i>
                {{ group.name }}
              </h2>
              <span class="column-count" :aria-label="memberCountLabel(filteredGroupMembers(group.id).length)">{{ filteredGroupMembers(group.id).length }}</span>
            </template>

            <!-- Rename mode -->
            <div v-else class="rename-field">
              <InputText
                v-model="renamingName"
                class="rename-input"
                :aria-label="`Neuer Name für ${group.name}`"
                :invalid="!!renameError"
                :aria-invalid="!!renameError || undefined"
                :aria-describedby="renameError ? `rename-error-${group.id}` : undefined"
                autofocus
                @keyup.enter="saveRename(group)"
                @keyup.escape="cancelRename"
              />
              <p v-if="renameError" :id="`rename-error-${group.id}`" class="field-error">{{ renameError }}</p>
            </div>
          </div>

          <!-- Actions: view mode -->
          <div v-if="renamingId !== group.id" class="column-actions">
            <Button
              icon="pi pi-pencil"
              text
              rounded
              severity="secondary"
              :aria-label="`Gruppe ${group.name} umbenennen`"
              v-tooltip.top="'Umbenennen'"
              @click="startRename(group)"
            />
            <Button
              icon="pi pi-trash"
              text
              rounded
              severity="danger"
              :aria-label="`Gruppe ${group.name} löschen`"
              v-tooltip.top="'Gruppe löschen'"
              @click="confirmDeleteGroup(group)"
            />
          </div>

          <!-- Actions: rename mode -->
          <div v-else class="column-actions">
            <Button
              icon="pi pi-check"
              text
              rounded
              :aria-label="`Namen für ${group.name} speichern`"
              v-tooltip.top="'Speichern'"
              :loading="store.saving"
              @click="saveRename(group)"
            />
            <Button
              icon="pi pi-times"
              text
              rounded
              severity="secondary"
              aria-label="Umbenennen abbrechen"
              v-tooltip.top="'Abbrechen'"
              @click="cancelRename"
            />
          </div>
        </div>

        <div class="column-body">
          <TransitionGroup name="card-list" tag="div" class="card-list">
            <MemberGroupCard
              v-for="member in filteredGroupMembers(group.id)"
              :key="member.id"
              :member="member"
              :groups="store.groups"
              :current-group-id="group.id"
              :department-names="departmentNames"
              :can-edit="canEdit"
              :is-dragging="draggingMemberId === member.id"
              @dragstart="onDragStart(member, group.id)"
              @dragend="onDragEnd"
              @toggle="toggleGroup(member, $event)"
              @remove="apply(member, resolveRemove(member, group))"
              @clear="clearDepartment(member, $event)"
            />
          </TransitionGroup>
          <div
            v-if="filteredGroupMembers(group.id).length === 0"
            class="empty-state"
          >
            <i
              :class="[
                'empty-icon pi',
                searchQuery ? 'pi-search' : 'pi-inbox',
              ]"
            ></i>
            <span>{{ searchQuery ? 'Keine Ergebnisse' : 'Noch keine Mitglieder' }}</span>
          </div>
        </div>
      </div>

      <!-- Add-group tile -->
      <button type="button" class="add-group-tile" @click="openCreateDialog">
        <i class="pi pi-plus-circle add-icon" aria-hidden="true"></i>
        <span>Gruppe anlegen</span>
      </button>
    </div>

    <!-- Create group dialog -->
    <AppDialog
      kind="short"
      v-model:visible="showCreateDialog"
      header="Gruppe anlegen"
      :style="{ width: 'min(420px, 92vw)' }"
    >
      <div class="dialog-field">
        <label for="new-group-name" class="field-label">Name der Gruppe</label>
        <InputText
          id="new-group-name"
          v-model="newGroupName"
          placeholder="z. B. Gruppe 1"
          class="w-full"
          autofocus
          :invalid="!!createError"
          :aria-invalid="!!createError || undefined"
          :aria-describedby="createError ? 'new-group-error' : undefined"
          @keyup.enter="createGroup"
        />
        <p v-if="createError" id="new-group-error" class="field-error">{{ createError }}</p>
      </div>
      <template #footer>
        <Button label="Abbrechen" text severity="secondary" @click="showCreateDialog = false" />
        <Button
          label="Gruppe anlegen"
          icon="pi pi-check"
          :disabled="!newGroupName.trim()"
          :loading="store.saving"
          @click="createGroup"
        />
      </template>
    </AppDialog>

    <div v-if="dragPreview" class="drag-preview" role="status" aria-live="polite">
      <span>{{ dragPreview.text }}</span>
      <span v-if="dragPreview.shiftTip"><kbd>Shift</kbd> halten zum Verschieben</span>
    </div>
  </AppPage>
</template>

<script setup lang="ts">
import AppPage from '@/components/layout/AppPage.vue'
import { computed, onMounted, ref } from 'vue'
import { useLinkedEntry } from '@/composables/useLinkedEntry'
import { useConfirm } from 'primevue/useconfirm'
import { useToast } from 'primevue/usetoast'
import Button from 'primevue/button'
import AppDialog from '@/components/common/AppDialog.vue'
import IconField from 'primevue/iconfield'
import InputIcon from 'primevue/inputicon'
import InputText from 'primevue/inputtext'
import StateView, { stateForError, type StateKind } from '@/components/common/StateView.vue'
import StatusBadge from '@/components/common/StatusBadge.vue'
import OverviewHeader from '@/components/layout/OverviewHeader.vue'
import MemberGroupCard from '@/components/members/atoms/MemberGroupCard.vue'
import { useQueryTableState } from '@/composables/useQueryTableState'
import { useAuthStore } from '@/stores/auth'
import { useDepartmentsStore } from '@/stores/departments'
import { useGroupsStore } from '@/stores/groups'
import type { Group, Member } from '@/types/members'
import { classifyApiError, getApiErrorMessage } from '@/utils/apiError'
import {
  isRefusal,
  resolveClear,
  resolveDrop,
  resolveRemove,
  resolveToggle,
  type GroupGesture,
} from '@/utils/groupMembership'

// ─── Constants ────────────────────────────────────────────────────────────────
const UNASSIGNED_KEY = '__unassigned__'

// ─── Store / services ─────────────────────────────────────────────────────────
const store = useGroupsStore()
const auth = useAuthStore()
const departmentsStore = useDepartmentsStore()
const confirm = useConfirm()
const toast = useToast()

// The server decides; this only hides gestures that would be refused anyway.
const canEdit = computed(() => auth.hasPerm('members.change_member'))
const canChangePolicy = computed(() => auth.hasPerm('members.change_group'))

// ─── Search ───────────────────────────────────────────────────────────────────
const { getString, syncToUrl } = useQueryTableState()
const searchQuery = ref(getString('search'))
let searchTimeout: ReturnType<typeof setTimeout> | undefined

function onSearchInput() {
  clearTimeout(searchTimeout)
  searchTimeout = setTimeout(() => syncToUrl({ search: searchQuery.value.trim() }), 300)
}

const memberCountLabel = (count: number) => (count === 1 ? '1 Mitglied' : `${count} Mitglieder`)

const matchesSearch = (member: Member) => {
  if (!searchQuery.value) return true
  const q = searchQuery.value.toLowerCase()
  return (
    member.full_name?.toLowerCase().includes(q) ||
    member.name?.toLowerCase().includes(q) ||
    member.lastname?.toLowerCase().includes(q)
  )
}

// ─── Derived lists ────────────────────────────────────────────────────────────
const totalMemberCount = computed(() => store.members.length)
const subtitle = computed(() => {
  if (loadState.value === 'loading') return 'Gruppen werden geladen …'
  const groups = store.groups.length
  const base = `${memberCountLabel(totalMemberCount.value)} · ${groups === 1 ? '1 Gruppe' : `${groups} Gruppen`}`
  return multiCount.value ? `${base} · ${multiCount.value} in mehreren Gruppen` : base
})

const departmentNames = computed<Record<number, string>>(() =>
  Object.fromEntries(departmentsStore.departments.map((department) => [department.id, department.name])),
)

/** Rule per department on the board: several groups allowed or one (GroupPolicy). */
const rules = computed(() => {
  const byDepartment = new Map<number | null, boolean>()
  store.groups.forEach((group) => {
    const key = group.department ?? null
    byDepartment.set(key, (byDepartment.get(key) ?? false) || !!group.allows_multiple)
  })
  const several = byDepartment.size > 1
  return [...byDepartment.entries()].map(([department, multiple]) => {
    const text = multiple ? 'mehrere Gruppen pro Mitglied' : 'eine Gruppe pro Mitglied'
    const name = department === null ? 'Zentrale Gruppen' : (departmentNames.value[department] ?? 'Abteilung')
    const label = several ? `${name}: ${text}` : (multiple ? 'Mehrere Gruppen pro Mitglied erlaubt' : 'Eine Gruppe pro Mitglied')
    return { key: String(department), label, multiple }
  })
})

const hint = computed<'mixed' | 'multiple' | 'single'>(() => {
  const modes = new Set(rules.value.map((rule) => rule.multiple))
  if (modes.size > 1) return 'mixed'
  if (modes.has(true)) return 'multiple'
  return 'single'
})

const multiCount = computed(() =>
  store.members.filter((member) => member.groups.filter((g) => store.groups.some((group) => group.id === g.id)).length > 1).length,
)

// "Ohne Gruppe": in none of the groups shown on this board (others may belong to another department).
const inBoard = (member: Member) => member.groups.some((g) => store.groups.some((group) => group.id === g.id))

const filteredUnassigned = computed(() =>
  store.members.filter((member) => !inBoard(member) && matchesSearch(member)),
)

const filteredGroupMembers = (groupId: number) =>
  store.members.filter((m) => m.groups.some((g) => g.id === groupId) && matchesSearch(m))

// ─── Drag-and-drop ────────────────────────────────────────────────────────────
const draggingMemberId = ref<number | null>(null)
const draggingFromGroupId = ref<number | null>(null)
const dragOverId = ref<string | null>(null)
const shiftHeld = ref(false)

// dragover fires continuously and carries the modifier state, so the preview follows the Shift key.
function onBoardDragOver(event: DragEvent) {
  shiftHeld.value = event.shiftKey
}

/** Live preview while dragging: what letting go here would do, and that Shift moves instead. */
const dragPreview = computed<{ text: string; shiftTip: boolean } | null>(() => {
  if (draggingMemberId.value === null || dragOverId.value === null) return null
  const member = store.members.find((m) => m.id === draggingMemberId.value)
  if (!member) return null
  const from = groupById(draggingFromGroupId.value)
  const to = dragOverId.value === UNASSIGNED_KEY ? null : groupById(Number(dragOverId.value))
  const gesture = resolveDrop({ member, from, to, shift: shiftHeld.value })
  if (!gesture) return null
  if (isRefusal(gesture)) return { text: gesture.refused, shiftTip: false }
  const moving = gesture.remove.length > 0 && gesture.add.length > 0
  const shiftTip = !!to?.allows_multiple && from !== null && !shiftHeld.value
  if (to === null) return { text: `Loslassen entfernt aus „${from?.name ?? ''}“.`, shiftTip: false }
  return { text: `Loslassen ${moving ? 'verschiebt nach' : 'fügt hinzu zu'} „${to.name}“.`, shiftTip }
})

function onDragStart(member: Member, fromGroupId: number | null) {
  draggingMemberId.value = member.id
  draggingFromGroupId.value = fromGroupId
}

function onDragEnd() {
  draggingMemberId.value = null
  dragOverId.value = null
  shiftHeld.value = false
}

const groupById = (id: number | null) => (id === null ? null : (store.groups.find((g) => g.id === id) ?? null))

async function onDrop(targetGroupId: number | null, event?: DragEvent) {
  dragOverId.value = null
  shiftHeld.value = false
  if (draggingMemberId.value === null) return
  const member = store.members.find((m) => m.id === draggingMemberId.value)
  draggingMemberId.value = null
  if (!member) return
  const gesture = resolveDrop({
    member,
    from: groupById(draggingFromGroupId.value),
    to: groupById(targetGroupId),
    shift: !!event?.shiftKey,
  })
  await apply(member, gesture)
}

// ─── Change groups (drag, menu, ✕) ──────────────────────────────────────────
async function apply(member: Member, gesture: GroupGesture) {
  if (gesture === null) return
  if (isRefusal(gesture)) {
    toast.add({ severity: 'warn', summary: 'Nicht möglich', detail: gesture.refused, life: 4000 })
    return
  }
  try {
    await store.changeMemberGroups(member.id, { add: gesture.add, remove: gesture.remove })
    toast.add({ severity: 'success', summary: 'Gespeichert', detail: gesture.message, life: 2500 })
  } catch (error) {
    toast.add({
      severity: 'error',
      summary: 'Nicht gespeichert',
      detail: getApiErrorMessage(error, `Die Gruppen von ${member.full_name} bleiben unverändert.`),
      life: 8000,
    })
  }
}

function toggleGroup(member: Member, groupId: number) {
  const group = groupById(groupId)
  if (group) void apply(member, resolveToggle(member, group))
}

function clearDepartment(member: Member, departmentId: number | null) {
  void apply(member, resolveClear(member, departmentId))
}

// ─── Create group ─────────────────────────────────────────────────────────────
const showCreateDialog = ref(false)
const newGroupName = ref('')
const createError = ref('')

function openCreateDialog() {
  newGroupName.value = ''
  createError.value = ''
  showCreateDialog.value = true
}

async function createGroup() {
  const name = newGroupName.value.trim()
  if (!name) {
    createError.value = 'Bitte einen Namen eingeben.'
    return
  }
  createError.value = ''
  try {
    await store.createGroup(name)
    showCreateDialog.value = false
    toast.add({ severity: 'success', summary: 'Angelegt', detail: `Gruppe „${name}“ angelegt.`, life: 2500 })
  } catch (error) {
    createError.value = getApiErrorMessage(error, 'Gruppe konnte nicht angelegt werden.')
  }
}

// ─── Rename group ─────────────────────────────────────────────────────────────
const renamingId = ref<number | null>(null)
const renamingName = ref('')
const renameError = ref('')

function startRename(group: Group) {
  renamingId.value = group.id
  renamingName.value = group.name
  renameError.value = ''
}

function cancelRename() {
  renamingId.value = null
  renameError.value = ''
}

async function saveRename(group: Group) {
  if (renamingId.value !== group.id) return
  const trimmed = renamingName.value.trim()
  if (!trimmed) {
    renameError.value = 'Bitte einen Namen eingeben.'
    return
  }
  if (trimmed === group.name) {
    cancelRename()
    return
  }
  try {
    await store.updateGroup(group.id, trimmed)
    cancelRename()
  } catch (error) {
    renameError.value = getApiErrorMessage(error, 'Name konnte nicht gespeichert werden.')
  }
}

// ─── Delete group ─────────────────────────────────────────────────────────────
function confirmDeleteGroup(group: Group) {
  const count = store.members.filter((m) => m.groups.some((g) => g.id === group.id)).length
  const detail =
    count > 0
      ? `Die Gruppe „${group.name}" hat ${count} Mitglied${count === 1 ? '' : 'er'}. Diese werden keiner Gruppe mehr zugewiesen.`
      : `Gruppe „${group.name}" wirklich löschen?`

  confirm.require({
    header: 'Gruppe löschen',
    message: detail,
    icon: 'pi pi-exclamation-triangle',
    acceptLabel: 'Löschen',
    acceptClass: 'p-button-danger',
    rejectLabel: 'Abbrechen',
    accept: () => deleteGroup(group),
  })
}

async function deleteGroup(group: Group) {
  try {
    await store.deleteGroup(group.id)
    toast.add({ severity: 'success', summary: 'Gelöscht', detail: `Gruppe „${group.name}" entfernt.`, life: 2500 })
  } catch (error) {
    toast.add({ severity: 'error', summary: 'Nicht gelöscht', detail: getApiErrorMessage(error, 'Gruppe konnte nicht gelöscht werden.'), life: 8000 })
  }
}

// ─── Init ─────────────────────────────────────────────────────────────────────
const loadState = ref<StateKind | null>('loading')
/** "?group=5" from the global search */
const linkedGroupId = useLinkedEntry('group', computed(() => loadState.value === null))

async function load() {
  loadState.value = 'loading'
  try {
    await Promise.all([store.fetchGroups(), store.fetchAllMembers()])
    loadState.value = null
  } catch (error) {
    loadState.value = stateForError(classifyApiError(error))
  }
}

onMounted(() => {
  void load()
  if (!departmentsStore.departments.length) void departmentsStore.fetchDepartments()
})
</script>

<style scoped>
/* ─── Layout ──────────────────────────────────────────────────────────────── */
.group-mgmt {
  height: 100%;
  overflow: hidden;
}

/* ─── Toolbar ────────────────────────────────────────────────────────────── */

.board-toolbar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--jf-space-1) var(--jf-space-2);
}

.board-rules {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--jf-space-1) var(--jf-space-2);
}

.board-rules__link {
  font-size: var(--jf-text-sm);
}

.board-search {
  flex: 0 1 320px;
}

.board-hint {
  margin: 0;
  font-size: var(--jf-text-sm);
  color: var(--jf-color-text-muted);
}

kbd {
  display: inline-block;
  padding: 0 0.4em;
  border: 1px solid var(--jf-color-border);
  border-bottom-width: 2px;
  border-radius: 4px;
  background: var(--jf-color-card);
  color: var(--jf-color-text);
  font-family: inherit;
  font-size: 0.85em;
  font-weight: 600;
  line-height: 1.5;
}

.drag-preview {
  position: fixed;
  bottom: var(--jf-space-4);
  left: 50%;
  z-index: 20;
  transform: translateX(-50%);
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--jf-space-1) var(--jf-space-2);
  max-width: calc(100vw - 2 * var(--jf-space-4));
  padding: var(--jf-space-1) var(--jf-space-3);
  border-radius: 999px;
  background: var(--jf-color-text);
  color: var(--jf-color-card);
  font-size: var(--jf-text-sm);
  box-shadow: var(--jf-shadow-lg);
  pointer-events: none;
}

.drag-preview kbd {
  background: transparent;
  color: inherit;
  border-color: currentcolor;
}

/* ─── Board ──────────────────────────────────────────────────────────────── */
.group-board {
  display: flex;
  flex-direction: row;
  align-items: flex-start;
  gap: var(--jf-space-2);
  padding-bottom: var(--jf-space-1);
  overflow-x: auto;
  overflow-y: hidden;
  flex: 1;
  /* Smooth scrolling on tablet touch */
  -webkit-overflow-scrolling: touch;
  scroll-snap-type: x proximity;
}

/* ─── Column ─────────────────────────────────────────────────────────────── */
.group-column {
  flex: 0 0 270px;
  display: flex;
  flex-direction: column;
  background: var(--p-content-hover-background);
  border: 1.5px solid var(--p-content-border-color);
  border-radius: 14px;
  max-height: calc(100vh - 200px);
  scroll-snap-align: start;
  transition: border-color 0.15s, box-shadow 0.15s;
}

.group-column.drop-target {
  border-color: var(--p-primary-400);
  box-shadow: 0 0 0 3px color-mix(in srgb, var(--p-primary-500) 25%, transparent);
  background: color-mix(in srgb, var(--p-primary-500) 10%, var(--p-content-background));
}

.group-column.linked-column {
  border-color: var(--p-primary-500);
  box-shadow: 0 0 0 1px var(--p-primary-500);
}

.unassigned-column {
  border-style: dashed;
  opacity: 0.85;
}

.unassigned-column.drop-target {
  opacity: 1;
}

/* ─── Column header ──────────────────────────────────────────────────────── */
.column-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.5rem;
  padding: 0.75rem 0.75rem 0.5rem;
  border-bottom: 1px solid var(--p-content-border-color);
  flex-shrink: 0;
}

.column-title-row {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  flex: 1;
  min-width: 0;
}

.column-name {
  margin: 0;
  font-size: 0.875rem;
  font-weight: 600;
  color: var(--p-text-color);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  display: flex;
  align-items: center;
  gap: 0.35rem;
}

.column-icon {
  font-size: 0.8rem;
  color: var(--p-text-muted-color);
}

.column-count {
  min-width: 1.75rem;
  padding: 0 var(--jf-space-1);
  border-radius: 999px;
  background: var(--surface-hover);
  color: var(--jf-color-text);
  font-size: var(--jf-text-xs);
  font-weight: var(--jf-weight-semibold);
  line-height: 1.5rem;
  text-align: center;
}

.rename-field {
  display: flex;
  flex: 1;
  flex-direction: column;
  gap: var(--jf-space-0-5);
  min-width: 0;
}

.rename-input {
  width: 100%;
  min-height: var(--jf-touch-target);
}

.field-error {
  margin: 0;
  font-size: 0.8125rem;
  font-weight: var(--jf-weight-semibold);
  color: var(--p-red-700);
}

.app-dark .field-error {
  color: var(--p-red-300);
}

.column-actions {
  display: flex;
  gap: 0.1rem;
  flex-shrink: 0;
}

.column-actions :deep(.p-button) {
  width: var(--jf-touch-target);
  height: var(--jf-touch-target);
}

/* ─── Column body ────────────────────────────────────────────────────────── */
.column-body {
  flex: 1;
  overflow-y: auto;
  padding: 0.5rem;
  display: flex;
  flex-direction: column;
}

/* ─── Card list transitions ──────────────────────────────────────────────── */
.card-list {
  display: flex;
  flex-direction: column;
  gap: 0.375rem;
  min-height: 2rem;
}

.card-list-move,
.card-list-enter-active,
.card-list-leave-active {
  transition: all 0.2s ease;
}

.card-list-enter-from,
.card-list-leave-to {
  opacity: 0;
  transform: translateY(-6px);
}

.card-list-leave-active {
  position: absolute;
  width: 100%;
}

/* ─── Empty state ────────────────────────────────────────────────────────── */
.empty-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 0.4rem;
  padding: 1.5rem 1rem;
  color: var(--p-text-muted-color);
  font-size: 0.8rem;
  text-align: center;
}

.empty-icon {
  font-size: 1.5rem;
  opacity: 0.4;
}

/* ─── Add-group tile ─────────────────────────────────────────────────────── */
.add-group-tile {
  font: inherit;
  background: transparent;
  flex: 0 0 200px;
  min-height: 120px;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 0.5rem;
  border: 2px dashed var(--p-content-border-color);
  border-radius: 14px;
  color: var(--p-text-muted-color);
  font-size: 0.875rem;
  cursor: pointer;
  transition: border-color 0.15s, color 0.15s, background 0.15s;
  scroll-snap-align: start;
  align-self: flex-start;
  padding: 1rem;
}

.add-group-tile:focus-visible {
  outline: var(--jf-focus-ring);
  outline-offset: 2px;
}

.add-group-tile:hover {
  border-color: var(--p-primary-400);
  color: var(--p-primary-400);
  background: color-mix(in srgb, var(--p-primary-500) 10%, var(--p-content-background));
}

.add-icon {
  font-size: 1.75rem;
}

/* ─── Dialog ─────────────────────────────────────────────────────────────── */
.dialog-field {
  display: flex;
  flex-direction: column;
  gap: 0.4rem;
  padding: 0.25rem 0;
}

.field-label {
  font-size: 0.875rem;
  font-weight: 500;
  color: var(--p-text-color);
}

/* ─── Responsive ─────────────────────────────────────────────────────────── */
@media (max-width: 767px) {
  .board-search {
    flex: 1 1 100%;
  }

  .group-board {
    flex-direction: column;
    overflow-x: hidden;
    overflow-y: auto;
    padding: 0;
  }

  .group-column {
    flex: none;
    width: 100%;
    max-height: none;
  }

  .add-group-tile {
    flex: none;
    width: 100%;
    min-height: 80px;
  }
}

@media (min-width: 768px) and (max-width: 1199px) {
  .group-column {
    flex: 0 0 240px;
  }
}
</style>

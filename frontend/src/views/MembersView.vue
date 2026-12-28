<template>
  <AppPage class="members-view">
    <OverviewHeader
      title="Mitglieder"
      :subtitle="subtitle"
    >
      <template #actions>
        <Button
          v-if="canExport(exportAuth.user, 'export_member', departmentsStore.activeDepartmentId)"
          label="Exportieren"
          icon="pi pi-download"
          severity="secondary"
          outlined
          :loading="membersStore.loading"
          @click="showExportDialog = true"
        />
        <Button
          v-if="canCreateDocuments"
          label="Dokument erstellen"
          icon="pi pi-file-word"
          severity="secondary"
          outlined
          @click="showDocumentDialog = true"
        />
        <Button
          v-if="!isMobile"
          label="Mitglied anlegen"
          icon="pi pi-plus"
          @click="router.push('/members/create')"
        />
      </template>
    </OverviewHeader>

    <!-- Inert until the saved settings are in place; they would overwrite an earlier choice. -->
    <MembersToolbar
      v-if="!isMobileSearchMode"
      :inert="!ready"
      :search="search"
      :filters="filters"
      :columns="filterColumns"
      :sort-columns="sortColumns"
      :sort-field="lazyParams.sortField"
      :sort-order="lazyParams.sortOrder"
      :total="membersStore.pagination.count"
      :loading="membersStore.loading"
      @update:search="setSearch"
      @update:filters="setFilters"
      @sort="setSort"
      @reset="resetFilters"
      @columns="showColumns = true"
      @show-columns="addColumns"
      @search-focus="onSearchFocus"
      @search-esc="closeMobileSearch"
    >
      <template #view>
        <MembersViewMenu
          :views="views"
          :current="currentView"
          :changed="viewChanged"
          :saving="viewsStore.saving"
          :error="viewsStore.error"
          :can-share="canShareViews"
          :scope-name="viewScope"
          @select="selectView"
          @share="shareView"
          @create="createView"
          @rename="renameView"
          @overwrite="overwriteView"
          @remove="confirmRemoveView"
          @clear-error="viewsStore.clearError"
        />
      </template>
    </MembersToolbar>

    <MembersStatsPanel
      :stats="stats"
      :loading="statsLoading"
      :expanded="statsExpanded"
      @toggle="toggleStats"
    />

    <div v-if="selection.length" class="selection-bar" role="status">
      <span>{{ selection.length }} {{ selection.length === 1 ? 'Mitglied' : 'Mitglieder' }} ausgewählt</span>
      <Button label="Auswahl aufheben" size="small" text @click="selection = []" />
    </div>

    <StateView v-if="membersStore.error && !membersStore.loading && !isMobileSearchMode" kind="error" :message="membersStore.error" @retry="loadData" />
    <MembersList
      v-else-if="!isMobileSearchMode"
      :members="painted ? membersStore.members : []"
      :loading="!painted || membersStore.loading"
      :first="lazyParams.first"
      :rows="lazyParams.rows"
      :total-records="membersStore.pagination.count"
      :departments="departmentsStore.departments"
      :columns="visibleColumns"
      :card-columns="cardColumns"
      :sort-field="lazyParams.sortField"
      :sort-order="lazyParams.sortOrder"
      :selectable="canCreateDocuments"
      v-model:selection="selection"
      @page="onPage"
      @sort="onSort"
      @view="(m) => router.push(`/members/${m.id}`)"
      @edit="(m) => router.push(`/members/${m.id}/edit`)"
      @delete="confirmDelete"
      @reorder="setColumns"
    >
      <template #empty>
        <StateView
          kind="empty"
          title="Keine Mitglieder gefunden"
          :message="narrowed ? 'Zu Suche und Filtern passt niemand.' : 'Lege das erste Mitglied an.'"
        >
          <Button v-if="narrowed" label="Suche und Filter zurücksetzen" icon="pi pi-filter-slash" severity="secondary" outlined @click="resetFilters" />
        </StateView>
      </template>
    </MembersList>

    <MembersColumnsDrawer
      v-model:visible="showColumns"
      :columns="availableColumns"
      :shown="visibleColumns"
      @change="setColumns"
      @reset="setColumns(defaultColumns(availableColumns))"
      :can-edit-cards="cardFieldsStore.canEdit"
      @edit-cards="editCards"
    />

    <AppDialog v-model:visible="showCardFields" header="Handykarten einstellen" :style="{ width: 'min(34rem, 94vw)' }">
      <MemberCardFieldsForm standalone />
    </AppDialog>

    <MembersSearchOverlay
      v-if="isMobileSearchMode"
      :search="search"
      :members="membersStore.members"
      :loading="membersStore.loading"
      :departments="departmentsStore.departments"
      @close="closeMobileSearch"
      @select="(m) => { closeMobileSearch(); router.push(`/members/${m.id}`) }"
      @update:search="setSearch"
    />

    <router-link v-if="isMobile && !isMobileSearchMode" to="/members/create" class="create-fab">
      <i class="pi pi-plus" aria-hidden="true"></i>Anlegen
    </router-link>

    <MemberExportDialog
      v-model="showExportDialog"
      :exporting="membersStore.loading"
      :extra-column-groups="exportColumnGroups"
      :view-columns="exportViewColumns"
      :match-count="membersStore.pagination.count"
      @export="handleExportExcel"
    />

    <DocumentGenerateDialog
      v-if="canCreateDocuments"
      :visible="showDocumentDialog"
      :selected="selection.map((member) => member.id)"
      :filters="listParams()"
      :match-count="membersStore.pagination.count"
      @close="showDocumentDialog = false"
      @manage="router.push('/members/document-templates')"
      @done="onDocumentCreated"
    />

    <MemberDeletionDialog
      v-model="showDeletionDialog"
      :member-name="deletionConflict.memberName"
      :transaction-count="deletionConflict.transactionCount"
      :loading="deletionLoading"
      @confirm="handleDeletionStrategy"
      @cancel="showDeletionDialog = false"
    />
  </AppPage>
</template>

<script setup lang="ts">
import AppPage from '@/components/layout/AppPage.vue'
import { useAuthStore } from '@/stores/auth'
import { canExport } from '@/utils/exportPermission'
import { afterPaint, whenIdle } from '@/utils/idle'
import { computed, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { useConfirm } from 'primevue/useconfirm'
import { useToast } from 'primevue/usetoast'
import Button from 'primevue/button'
import AppDialog from '@/components/common/AppDialog.vue'
import { useMembersStore } from '@/stores/members'
import { useDepartmentsStore } from '@/stores/departments'
import { membersApi, parentsApi } from '@/api/members'
import type { Member } from '@/types/members'
import type { Parent } from '@/types/parents'
import type { MemberDeletionStrategy } from '@/types/inventory'
import { defaultColumns, useMembersTableState } from '@/composables/useMembersTableState'
import { useMemberColumns } from '@/composables/useMemberColumns'
import { useMemberCard } from '@/composables/useMemberCard'
import { useMemberCardFieldsStore } from '@/stores/memberCardFields'
import { useMemberViewsStore } from '@/stores/memberViews'
import type { ExportScope } from '@/components/members/molecules/MemberExportDialog.vue'
import { useMembersMobileSearch } from '@/composables/useMembersMobileSearch'
import { useMembersStats } from '@/composables/useMembersStats'
import { useMobile } from '@/composables/useMobile'
import OverviewHeader from '@/components/layout/OverviewHeader.vue'
import StateView from '@/components/common/StateView.vue'
import MembersToolbar from '@/components/members/organisms/MembersToolbar.vue'
import MembersViewMenu from '@/components/members/molecules/MembersViewMenu.vue'
import MemberCardFieldsForm from '@/components/members/molecules/MemberCardFieldsForm.vue'
import MembersColumnsDrawer from '@/components/members/molecules/MembersColumnsDrawer.vue'
import MembersStatsPanel from '@/components/members/molecules/MembersStatsPanel.vue'
import MembersSearchOverlay from '@/components/members/molecules/MembersSearchOverlay.vue'
import MembersList from '@/components/members/organisms/MembersList.vue'
import MemberExportDialog from '@/components/members/molecules/MemberExportDialog.vue'
import DocumentGenerateDialog from '@/components/documents/organisms/DocumentGenerateDialog.vue'
import MemberDeletionDialog from '@/components/members/molecules/MemberDeletionDialog.vue'
import { getApiErrorMessage, readBlobError } from '@/utils/apiError'

const exportAuth = useAuthStore()
const router = useRouter()
const membersStore = useMembersStore()
const departmentsStore = useDepartmentsStore()
const confirm = useConfirm()
const toast = useToast()

const showExportDialog = ref(false)
const showDeletionDialog = ref(false)
const deletionLoading = ref(false)
const deletionConflict = ref({ memberName: '', transactionCount: 0 })
let pendingDeleteMember: Member | null = null

const viewsStore = useMemberViewsStore()
const showColumns = ref(false)
const ready = ref(false)
/** Drawing the table takes a moment; the page itself appears before it. */
const painted = ref(false)
const cardFieldsStore = useMemberCardFieldsStore()
const showCardFields = ref(false)
const { isMobile } = useMobile()
const { availableColumns, views, canShareViews, viewScope, loadColumns, exportColumnGroups, exportKeys } = useMemberColumns()
const {
  search, filters, visibleColumns, filterColumns, sortColumns, lazyParams, currentView, viewChanged, activeView,
  snapshot, applyView, restore, persist, listParams, loadData, onPage, onSort, setSort, setSearch, setFilters, resetFilters, setColumns, addColumns,
} = useMembersTableState(() => availableColumns.value, () => views.value, () => (isMobile.value ? cardColumns.value : []))
const { cardColumns, loadCardFields } = useMemberCard(() => availableColumns.value, () => visibleColumns.value)
// The cards may need fields the table did not ask for: turned phone, changed setting.
watch(() => isMobile.value && cardColumns.value.map((column) => column.include ?? '').join(), (now) => { if (now && ready.value) void loadData() })
const narrowed = computed(() => search.value.trim() !== '' || Object.keys(filters.value).length > 0)
const exportViewColumns = computed(() => ['name', 'lastname', ...visibleColumns.value.flatMap(exportKeys)])
const { isMobileSearchMode, onSearchFocus, closeMobileSearch } = useMembersMobileSearch()
const { stats, statsLoading, statsExpanded, toggleStats, loadStats } = useMembersStats()

const showDocumentDialog = ref(false)
const selection = ref<Member[]>([])
const canCreateDocuments = computed(
  () =>
    exportAuth.hasPerm('documents.view_documenttemplate') &&
    canExport(exportAuth.user, 'export_member', departmentsStore.activeDepartmentId),
)

// Ticked members of the previous department would no longer be visible in the list.
watch(() => departmentsStore.activeDepartmentId, () => { selection.value = [] })

function onDocumentCreated(count: number) {
  showDocumentDialog.value = false
  toast.add({
    severity: 'success',
    summary: 'Dokument erstellt',
    detail: `Word-Datei für ${count} ${count === 1 ? 'Mitglied' : 'Mitglieder'} heruntergeladen`,
    life: 3000,
  })
}

const subtitle = computed(() => {
  const count = membersStore.pagination.count
  const department = departmentsStore.activeDepartment
  const scope = department ? ` in ${department.code}` : ''
  return !ready.value || (membersStore.loading && !count) ? 'Mitglieder werden geladen …' : `${count} ${count === 1 ? 'Mitglied' : 'Mitglieder'}${scope}`
})

onMounted(async () => {
  // Counts only, so the collapsed header already shows the current member count (#66).
  void loadStats()
  // Columns depend on groups, qualification types and additional fields, the saved choice on the columns.
  await Promise.all([loadColumns(), loadCardFields()])
  await restore()
  ready.value = true
  await afterPaint()
  painted.value = true
  await loadData()
  // Again after a change or a while; otherwise the answer is still there.
  whenIdle(() => void membersStore.preloadAllMembers())
})

function editCards() {
  showColumns.value = false
  showCardFields.value = true
}

function selectView(key: string) {
  if (applyView(key)) return
  toast.add({
    severity: 'warn',
    summary: 'Ansicht nur teilweise übernommen',
    detail: 'Mindestens ein Filter gilt für dich nicht: Dir fehlt das Recht, oder die Auswahl gibt es nicht mehr.',
    life: 8000,
  })
}

async function shareView(shared: boolean) {
  const saved = await viewsStore.update(Number(activeView.value), { shared })
  if (!saved) {
    toast.add({ severity: 'error', summary: 'Fehler', detail: viewsStore.error ?? 'Freigabe konnte nicht geändert werden', life: 8000 })
    return
  }
  const detail = shared ? `Alle in ${viewScope.value} sehen jetzt „${saved.name}“` : `„${saved.name}“ siehst nur noch du`
  toast.add({ severity: 'success', summary: shared ? 'Ansicht freigegeben' : 'Freigabe beendet', detail, life: 3000 })
}

async function createView(name: string, shared: boolean, done: () => void) {
  const saved = await viewsStore.create(departmentsStore.activeDepartmentId, name, snapshot(), shared)
  if (!saved) return
  activeView.value = String(saved.id)
  persist()
  done()
  toast.add({ severity: 'success', summary: 'Ansicht gespeichert', detail: `„${saved.name}“ ${shared ? `sehen jetzt alle in ${viewScope.value}` : 'steht jetzt unter „Meine Ansichten“'}`, life: 3000 })
}

async function renameView(name: string, done: () => void) {
  if (await viewsStore.update(Number(activeView.value), { name })) done()
}

async function overwriteView(done: () => void) {
  const saved = await viewsStore.update(Number(activeView.value), { data: snapshot() })
  if (saved) done()
  toast.add(
    saved
      ? { severity: 'success', summary: 'Ansicht aktualisiert', detail: `„${saved.name}“ enthält jetzt die gezeigten Spalten und Filter`, life: 3000 }
      : { severity: 'error', summary: 'Fehler', detail: viewsStore.error ?? 'Ansicht konnte nicht gespeichert werden', life: 8000 },
  )
}

function confirmRemoveView() {
  const view = currentView.value
  if (!view || view.builtIn) return
  confirm.require({
    message: `Möchtest du die Ansicht „${view.name}“ ${view.shared ? `für alle in ${viewScope.value} ` : ''}löschen? Mitglieder bleiben unverändert.`,
    header: 'Ansicht löschen',
    icon: 'pi pi-exclamation-triangle',
    acceptLabel: 'Ja, löschen',
    rejectLabel: 'Abbrechen',
    acceptClass: 'p-button-danger',
    accept: async () => {
      if (await viewsStore.remove(Number(view.key))) applyView('standard')
      else toast.add({ severity: 'error', summary: 'Fehler', detail: viewsStore.error ?? 'Ansicht konnte nicht gelöscht werden', life: 8000 })
    },
  })
}

const confirmDelete = (member: Member) => {
  const orphanedParents = (member.parents || []).filter(
    (p) => p.children.length === 1 && p.children[0] === member.id,
  )

  confirm.require({
    message: `Möchten Sie ${member.full_name} wirklich löschen?`,
    header: 'Löschen bestätigen',
    icon: 'pi pi-exclamation-triangle',
    acceptLabel: 'Ja, löschen',
    rejectLabel: 'Abbrechen',
    acceptClass: 'p-button-danger',
    accept: async () => {
      try {
        await membersStore.deleteMember(member.id)
        selection.value = selection.value.filter((entry) => entry.id !== member.id)
        toast.add({ severity: 'success', summary: 'Erfolg', detail: 'Mitglied wurde gelöscht', life: 3000 })
        loadData()

        if (orphanedParents.length > 0) {
          promptOrphanedParentsDeletion(orphanedParents)
        }
      } catch (err: unknown) {
        const axiosErr = err as { response?: { status?: number; data?: { transaction_count?: number; member_name?: string } } }
        if (axiosErr.response?.status === 409 && axiosErr.response.data?.transaction_count !== undefined) {
          deletionConflict.value = {
            memberName: axiosErr.response.data.member_name ?? member.full_name,
            transactionCount: axiosErr.response.data.transaction_count,
          }
          pendingDeleteMember = member
          showDeletionDialog.value = true
        } else {
          toast.add({ severity: 'error', summary: 'Fehler', detail: getApiErrorMessage(err, 'Mitglied konnte nicht gelöscht werden'), life: 8000 })
        }
      }
    },
  })
}

async function handleDeletionStrategy(strategy: MemberDeletionStrategy) {
  if (!pendingDeleteMember) return
  const member = pendingDeleteMember
  deletionLoading.value = true
  try {
    await membersApi.deleteWithStrategy(member.id, strategy)
    membersStore.members = membersStore.members.filter((m) => m.id !== member.id)
    selection.value = selection.value.filter((entry) => entry.id !== member.id)
    showDeletionDialog.value = false
    pendingDeleteMember = null
    toast.add({ severity: 'success', summary: 'Erfolg', detail: 'Mitglied wurde gelöscht', life: 3000 })
    loadData()
  } catch (error) {
    toast.add({ severity: 'error', summary: 'Fehler', detail: getApiErrorMessage(error, 'Mitglied konnte nicht gelöscht werden'), life: 8000 })
  } finally {
    deletionLoading.value = false
  }
}

function promptOrphanedParentsDeletion(orphanedParents: Parent[]) {
  const parentNames = orphanedParents.map((p) => p.full_name).join(', ')
  confirm.require({
    message: `${orphanedParents.length === 1 ? 'Der folgende Elternteil hat' : 'Die folgenden Elternteile haben'} nun kein verknüpftes Mitglied mehr: ${parentNames}. Möchten Sie ${orphanedParents.length === 1 ? 'diesen' : 'diese'} ebenfalls löschen?`,
    header: 'Eltern ohne Kind',
    icon: 'pi pi-exclamation-triangle',
    acceptLabel: 'Ja, löschen',
    rejectLabel: 'Behalten',
    accept: async () => {
      try {
        await Promise.all(orphanedParents.map((p) => parentsApi.delete(p.id)))
        toast.add({ severity: 'success', summary: 'Eltern gelöscht', detail: `${orphanedParents.length === 1 ? 'Elternteil wurde' : 'Elternteile wurden'} gelöscht`, life: 3000 })
      } catch (err) {
        toast.add({ severity: 'error', summary: 'Fehler', detail: getApiErrorMessage(err, 'Elternteile konnten nicht gelöscht werden'), life: 8000 })
      }
    },
  })
}

const handleExportExcel = async (columns: string[], scope: ExportScope) => {
  try {
    await membersStore.exportExcel(columns, scope === 'matches' ? listParams() : undefined)
    showExportDialog.value = false
    toast.add({
      severity: 'success',
      summary: 'Erfolg',
      detail: 'Mitgliederliste wurde erfolgreich exportiert',
      life: 3000
    })
  } catch (err) {
    toast.add({
      severity: 'error',
      summary: 'Fehler',
      detail: getApiErrorMessage(await readBlobError(err), 'Export fehlgeschlagen'),
      life: 8000
    })
  }
}

</script>

<style scoped>
.members-view {
  padding-bottom: var(--jf-space-6);
}

.selection-bar {
  display: flex;
  align-items: center;
  gap: var(--jf-space-1);
  padding: var(--jf-space-0-5) var(--jf-space-2);
  border-radius: var(--jf-radius-md);
  background: var(--jf-color-selected);
  color: var(--jf-color-selected-text);
  font-weight: var(--jf-weight-medium);
}

.create-fab {
  position: fixed;
  right: var(--jf-space-2);
  bottom: calc(80px + env(safe-area-inset-bottom, 0px));
  z-index: 950;
  display: inline-flex;
  align-items: center;
  gap: var(--jf-space-1);
  min-height: 56px;
  padding: 0 var(--jf-space-3);
  border-radius: 16px;
  background: var(--jf-color-primary);
  color: var(--jf-color-on-primary);
  font-weight: var(--jf-weight-semibold);
  text-decoration: none;
  box-shadow: var(--jf-shadow-lg);
}

@media (max-width: 480px) {
  /* gap between header, filters, stats and list: 1rem -> 0.5rem */

  /* header: padding-bottom 1.5rem -> 0.25rem, gaps 1.5rem -> 0.5rem */

  .members-view :deep(.overview-header__subtitle) {
    font-size: var(--jf-text-sm);
  }
}
</style>


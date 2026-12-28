<template>
  <AppPage>
    <OverviewHeader
      title="Dokumentvorlagen"
      subtitle="Word- und PowerPoint-Dateien für Urkunden und Serienbriefe"
      back-to="/members"
      back-label="Mitglieder"
    >
      <template #actions>
        <Button v-if="canAdd" label="Vorlage hochladen" icon="pi pi-upload" @click="openDialog(null)" />
      </template>
    </OverviewHeader>

    <PageSection>
      <Message v-if="store.error && !dialogOpen" severity="error" :closable="false">{{ store.error }}</Message>
      <StateView v-if="store.loading" kind="loading" />
      <StateView
        v-else-if="!store.templates.length && !store.error"
        kind="empty"
        title="Noch keine Vorlagen"
        message="Am schnellsten geht es mit einem Beispiel: herunterladen, anpassen, hier hochladen."
      />
      <ul v-else class="templates">
        <li v-for="template in store.templates" :key="template.id" class="templates__row" :class="{ 'templates__row--linked': linkedId === template.id }" :data-entry="template.id" :aria-current="linkedId === template.id || undefined">
          <div class="templates__text">
            <strong>{{ template.name }}</strong>
            <span v-if="template.description">{{ template.description }}</span>
            <small>{{ template.kind === 'operation' ? 'Einsatzbestätigung · ' : '' }}{{ scopeName(template.department) }} · geändert am {{ formatDate(template.updated_at) }}</small>
          </div>
          <StatusBadge v-if="!template.is_active" label="Inaktiv" />
          <div class="templates__actions">
            <Button icon="pi pi-download" text rounded severity="secondary" :aria-label="`${template.name} herunterladen`" v-tooltip.top="'Vorlage herunterladen'" @click="store.downloadTemplate(template)" />
            <Button v-if="template.can_change" icon="pi pi-pencil" text rounded severity="secondary" :aria-label="`${template.name} bearbeiten`" v-tooltip.top="'Bearbeiten oder Datei ersetzen'" @click="openDialog(template)" />
            <Button v-if="template.can_delete" icon="pi pi-trash" text rounded severity="danger" :aria-label="`${template.name} löschen`" v-tooltip.top="'Löschen'" @click="confirmDelete(template)" />
          </div>
        </li>
      </ul>
      <div class="samples">
        <span>Beispiele zum Anpassen:</span>
        <Button label="Serienbrief" icon="pi pi-download" size="small" text @click="store.downloadSample('letter')" />
        <Button label="Urkunde (Word)" icon="pi pi-download" size="small" text @click="store.downloadSample('certificate')" />
        <Button label="Urkunde (PowerPoint)" icon="pi pi-download" size="small" text @click="store.downloadSample('slides')" />
        <Button v-if="moduleEnabled('operations')" label="Einsatzbestätigung" icon="pi pi-download" size="small" text @click="store.downloadSample('confirmation')" />
        <Button label="Demo mit allen Möglichkeiten" icon="pi pi-download" size="small" text @click="store.downloadSample('demo')" />
      </div>
    </PageSection>

    <PlaceholderReference :placeholders="store.placeholders" />

    <DocumentTemplateDialog
      :visible="dialogOpen"
      :template="editing"
      :scopes="scopes"
      :default-scope="departmentsStore.activeDepartmentId ?? scopes[0]?.id ?? 0"
      @close="closeDialog"
      @saved="onSaved"
    />
  </AppPage>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useConfirm } from 'primevue/useconfirm'
import { useToast } from 'primevue/usetoast'
import Button from 'primevue/button'
import Message from 'primevue/message'
import StateView from '@/components/common/StateView.vue'
import StatusBadge from '@/components/common/StatusBadge.vue'
import AppPage from '@/components/layout/AppPage.vue'
import OverviewHeader from '@/components/layout/OverviewHeader.vue'
import PageSection from '@/components/layout/PageSection.vue'
import DocumentTemplateDialog from '@/components/documents/molecules/DocumentTemplateDialog.vue'
import PlaceholderReference from '@/components/documents/organisms/PlaceholderReference.vue'
import { moduleEnabled } from '@/composables/useClientConfiguration'
import { useLinkedEntry } from '@/composables/useLinkedEntry'
import { useAuthStore } from '@/stores/auth'
import { useDepartmentsStore } from '@/stores/departments'
import { useDocumentTemplatesStore } from '@/stores/documentTemplates'
import type { DocumentTemplate } from '@/types/documents'

const store = useDocumentTemplatesStore()
const departmentsStore = useDepartmentsStore()
const auth = useAuthStore()
const confirm = useConfirm()
const toast = useToast()

/** "?template=5" from the global search */
const linkedId = useLinkedEntry('template', computed(() => !store.loading && store.templates.length > 0))
const dialogOpen = ref(false)
const editing = ref<DocumentTemplate | null>(null)

const canAdd = computed(() => auth.hasPerm('documents.add_documenttemplate'))
// The server decides which of these the user may write to.
const scopes = computed(() => [
  ...(auth.user?.is_superuser || auth.user?.has_org_wide_access
    ? [{ id: 0, name: 'Ganze Organisation (alle Abteilungen)' }]
    : []),
  ...departmentsStore.departments.map((department) => ({ id: department.id, name: department.name })),
])

onMounted(() => {
  void store.fetchTemplates()
  void store.fetchPlaceholders()
  if (!departmentsStore.departments.length) void departmentsStore.fetchDepartments()
})

function scopeName(department: number | null) {
  if (department === null) return 'Ganze Organisation'
  return departmentsStore.departments.find((entry) => entry.id === department)?.name ?? 'Abteilung'
}

function formatDate(value: string) {
  return new Date(value).toLocaleDateString('de-DE', { day: '2-digit', month: '2-digit', year: 'numeric' })
}

function openDialog(template: DocumentTemplate | null) {
  editing.value = template
  dialogOpen.value = true
}

function closeDialog() {
  dialogOpen.value = false
  store.clearError()
}

function onSaved() {
  dialogOpen.value = false
  toast.add({ severity: 'success', summary: 'Gespeichert', detail: 'Die Vorlage ist geprüft und gespeichert.', life: 3000 })
}

function confirmDelete(template: DocumentTemplate) {
  confirm.require({
    message: `Vorlage „${template.name}“ löschen? Bereits erstellte Dokumente bleiben erhalten.`,
    header: 'Löschen bestätigen',
    acceptLabel: 'Löschen',
    rejectLabel: 'Abbrechen',
    acceptClass: 'p-button-danger',
    accept: () => store.remove(template.id),
  })
}
</script>

<style scoped>
.templates {
  margin: 0;
  padding: 0;
  list-style: none;
}

.templates__row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--jf-space-1) var(--jf-space-2);
  padding: var(--jf-space-1-5) 0;
  border-bottom: 1px solid var(--jf-color-border);
}

.templates__row--linked {
  box-shadow: inset 3px 0 0 var(--p-primary-500);
  padding-left: var(--jf-space-2);
}

.templates__text {
  display: flex;
  flex: 1 1 14rem;
  flex-direction: column;
  min-width: 0;
  overflow-wrap: anywhere;
}

.templates__text small,
.samples span {
  font-size: var(--jf-text-sm);
  color: var(--jf-color-text-muted);
}

.templates__actions {
  display: flex;
}

.samples {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--jf-space-1);
  margin-top: var(--jf-space-2);
}
</style>

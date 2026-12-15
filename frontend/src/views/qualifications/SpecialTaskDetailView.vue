<script setup lang="ts">
import AppPage from '@/components/layout/AppPage.vue'
import OverviewHeader from '@/components/layout/OverviewHeader.vue'
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useQualificationsStore } from '@/stores/qualifications'
import AttachmentsSection from '@/components/qualifications/organisms/AttachmentsSection.vue'
import Card from 'primevue/card'
import Button from 'primevue/button'
import Tag from 'primevue/tag'
import Message from 'primevue/message'
import Skeleton from 'primevue/skeleton'
import { useConfirm } from 'primevue/useconfirm'
import { useToast } from 'primevue/usetoast'
import { getApiErrorMessage } from '@/utils/apiError'

const route = useRoute()
const router = useRouter()
const qualificationsStore = useQualificationsStore()
const confirm = useConfirm()
const toast = useToast()

const taskId = computed(() => Number(route.params.id))
const specialTask = computed(() => qualificationsStore.currentSpecialTask)
const loading = computed(() => qualificationsStore.loadingDetail)
const loadError = ref<string | null>(null)

function formatDate(value: string | null): string {
  if (!value) return '-'
  return new Date(value).toLocaleDateString('de-DE')
}

function getStatusSeverity(): 'success' | 'warn' {
  if (!specialTask.value) return 'success'
  return specialTask.value.is_active ? 'success' : 'warn'
}

function getStatusLabel(): string {
  if (!specialTask.value) return ''
  return specialTask.value.is_active ? 'Aktiv' : 'Beendet'
}

async function loadSpecialTask() {
  if (!taskId.value) {
    loadError.value = 'Ungültige Sonderaufgabe.'
    return
  }

  loadError.value = null

  try {
    await qualificationsStore.fetchSpecialTask(taskId.value)
  } catch (error) {
    loadError.value = getApiErrorMessage(error, 'Die Sonderaufgabe konnte nicht geladen werden.')
  }
}

function navigateBack() {
  router.push('/qualifications')
}

function navigateToEdit() {
  if (taskId.value) {
    router.push(`/qualifications/specialtasks/${taskId.value}/edit`)
  }
}

function handleEndTask() {
  if (!taskId.value || !specialTask.value?.is_active) return

  confirm.require({
    message: 'Möchtest du diese Sonderaufgabe als beendet markieren?',
    header: 'Sonderaufgabe beenden',
    icon: 'pi pi-exclamation-triangle',
    acceptLabel: 'Beenden',
    rejectLabel: 'Abbrechen',
    acceptClass: 'p-button-warn',
    accept: async () => {
      try {
        await qualificationsStore.endSpecialTask(taskId.value)
        await loadSpecialTask()
        toast.add({
          severity: 'success',
          summary: 'Sonderaufgabe beendet',
          detail: 'Die Sonderaufgabe wurde erfolgreich beendet.',
          life: 3000
        })
      } catch (error) {
        toast.add({
          severity: 'error',
          summary: 'Fehler',
          detail: getApiErrorMessage(error, 'Sonderaufgabe konnte nicht beendet werden.'),
          life: 4000
        })
      }
    }
  })
}

function handleDeleteTask() {
  if (!taskId.value) return

  confirm.require({
    message: 'Soll diese Sonderaufgabe dauerhaft gelöscht werden?',
    header: 'Sonderaufgabe löschen',
    icon: 'pi pi-exclamation-triangle',
    acceptLabel: 'Löschen',
    rejectLabel: 'Abbrechen',
    acceptClass: 'p-button-danger',
    accept: async () => {
      try {
        await qualificationsStore.deleteSpecialTask(taskId.value)
        toast.add({
          severity: 'success',
          summary: 'Sonderaufgabe gelöscht',
          detail: 'Die Sonderaufgabe wurde entfernt.',
          life: 3000
        })
        navigateBack()
      } catch (error) {
        toast.add({
          severity: 'error',
          summary: 'Fehler',
          detail: getApiErrorMessage(error, 'Sonderaufgabe konnte nicht gelöscht werden.'),
          life: 4000
        })
      }
    }
  })
}

onMounted(loadSpecialTask)

watch(
  () => route.params.id,
  () => {
    loadSpecialTask()
  }
)
</script>

<template>
  <AppPage class="special-task-detail">
    <OverviewHeader
      :title="specialTask?.task_name ?? 'Sonderaufgabe'"
      :subtitle="specialTask?.person_name"
      back-to="/qualifications"
      back-label="Qualifikationen"
    >
      <template v-if="specialTask" #badge>
        <Tag :severity="getStatusSeverity()" :value="getStatusLabel()" />
      </template>
      <template v-if="specialTask" #actions>
        <Button label="Löschen" icon="pi pi-trash" severity="danger" text @click="handleDeleteTask" />
        <Button
          label="Beenden"
          icon="pi pi-check"
          severity="secondary"
          outlined
          :disabled="!specialTask.is_active"
          @click="handleEndTask"
        />
        <Button label="Bearbeiten" icon="pi pi-pencil" @click="navigateToEdit" />
      </template>
    </OverviewHeader>

      <Message v-if="loadError" severity="error" :closable="false">
        {{ loadError }}
      </Message>

      <Card v-if="loading">
      <template #content>
        <div class="skeleton-grid">
          <Skeleton height="2rem" width="60%" />
          <Skeleton height="1.5rem" width="40%" />
          <div class="detail-grid">
            <Skeleton height="1.5rem" width="100%" v-for="index in 5" :key="index" />
          </div>
        </div>
      </template>
    </Card>

    <Card v-else-if="specialTask">
      <template #content>
        <div class="detail-grid">
          <div class="detail-row">
            <span class="detail-label">Startdatum</span>
            <span class="detail-value">{{ formatDate(specialTask.start_date) }}</span>
          </div>
          <div class="detail-row">
            <span class="detail-label">Enddatum</span>
            <span class="detail-value">
              {{ specialTask.end_date ? formatDate(specialTask.end_date) : 'Noch aktiv' }}
            </span>
          </div>
          <div class="detail-row">
            <span class="detail-label">Dauer</span>
            <span class="detail-value">{{ specialTask.duration_days }} Tage</span>
          </div>
          <div class="detail-row">
            <span class="detail-label">Zugewiesen an Benutzer</span>
            <span class="detail-value">{{ specialTask.user_name || '-' }}</span>
          </div>
        </div>

        <div class="notes-section">
          <h3>Notizen</h3>
          <p v-if="specialTask.note" class="note">{{ specialTask.note }}</p>
          <p v-else class="note empty">Keine Notizen hinterlegt.</p>
        </div>
      </template>
    </Card>

      <AttachmentsSection
        v-if="specialTask"
        :source-id="specialTask.id"
        source-type="specialTask"
        :initial-attachments="specialTask.attachments || []"
      />
  </AppPage>
</template>

<style scoped>
.detail-grid {
  display: grid;
  gap: 0.75rem;
  margin-bottom: 1.5rem;
}

.detail-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 0.5rem 0;
  border-bottom: 1px solid var(--surface-border);
}

.detail-row:last-child {
  border-bottom: none;
}

.detail-label {
  font-weight: 600;
  color: var(--text-color-secondary);
}

.detail-value {
  color: var(--text-color);
}

.notes-section h3 {
  margin-top: 0;
}

.note {
  margin: 0;
  white-space: pre-line;
}

.note.empty {
  color: var(--text-color-secondary);
  font-style: italic;
}

.skeleton-grid {
  display: flex;
  flex-direction: column;
  gap: 1rem;
}

@media (max-width: 768px) {
  .detail-row {
    flex-direction: column;
    align-items: flex-start;
    gap: 0.25rem;
  }
}
</style>

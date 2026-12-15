<script setup lang="ts">
import AppPage from '@/components/layout/AppPage.vue'
import OverviewHeader from '@/components/layout/OverviewHeader.vue'
import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import SpecialTaskForm from '@/components/qualifications/organisms/SpecialTaskForm.vue'
import AttachmentsSection from '@/components/qualifications/organisms/AttachmentsSection.vue'
import Button from 'primevue/button'
import { useToast } from 'primevue/usetoast'

const route = useRoute()
const router = useRouter()
const toast = useToast()

const taskId = computed(() => Number(route.params.id))

function handleSuccess(id: number) {
  toast.add({
    severity: 'success',
    summary: 'Erfolg',
    detail: 'Sonderaufgabe wurde aktualisiert.',
    life: 3000
  })
  router.push(`/qualifications/specialtasks/${id}`)
}

function handleCancel() {
  if (taskId.value) {
    router.push(`/qualifications/specialtasks/${taskId.value}`)
  } else {
    router.push('/qualifications')
  }
}
</script>

<template>
  <AppPage class="edit-view">
    <OverviewHeader
      title="Sonderaufgabe bearbeiten"
      subtitle="Passe die Details dieser Aufgabe an."
      :back-to="taskId ? `/qualifications/specialtasks/${taskId}` : '/qualifications'"
      back-label="Sonderaufgabe"
    />

    <SpecialTaskForm
      v-if="taskId"
      :task-id="taskId"
      @success="handleSuccess"
      @cancel="handleCancel"
    />

    <AttachmentsSection
      v-if="taskId"
      :source-id="taskId"
      source-type="specialTask"
    />

    <div v-else class="invalid-state">
      <i class="pi pi-exclamation-triangle"></i>
      <p>Die Sonderaufgabe konnte nicht gefunden werden.</p>
      <Button label="Zur Übersicht" @click="router.push('/qualifications')" />
    </div>
  </AppPage>
</template>

<style scoped>
.invalid-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 1rem;
  padding: 3rem;
  border: 1px dashed var(--surface-border);
  border-radius: var(--border-radius);
  color: var(--text-color-secondary);
}

.invalid-state i {
  font-size: 2rem;
}
</style>

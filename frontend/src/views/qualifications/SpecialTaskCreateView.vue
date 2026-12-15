<script setup lang="ts">
import AppPage from '@/components/layout/AppPage.vue'
import OverviewHeader from '@/components/layout/OverviewHeader.vue'
import { onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { useQualificationsStore } from '@/stores/qualifications'
import SpecialTaskForm from '@/components/qualifications/organisms/SpecialTaskForm.vue'
import { useToast } from 'primevue/usetoast'

const router = useRouter()
const qualificationsStore = useQualificationsStore()
const toast = useToast()

onMounted(async () => {
  // Pre-load data needed for the form
  await qualificationsStore.fetchSpecialTaskTypes()
})

const handleFormSuccess = async (taskId: number) => {
  toast.add({
    severity: 'success',
    summary: 'Erfolg',
    detail: 'Sonderaufgabe erfolgreich erstellt',
    life: 3000
  })
  // Navigate to the detail view of the newly created special task
  router.push({ name: 'specialtask-detail', params: { id: String(taskId) } })
}

const handleFormCancel = () => {
  router.push('/qualifications')
}
</script>

<template>
  <AppPage>
    <OverviewHeader title="Neue Sonderaufgabe" back-to="/qualifications" back-label="Qualifikationen" />

    <SpecialTaskForm
      @success="handleFormSuccess"
      @cancel="handleFormCancel"
    />
  </AppPage>
</template>

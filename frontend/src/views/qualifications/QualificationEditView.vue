<script setup lang="ts">
import AppPage from '@/components/layout/AppPage.vue'
import OverviewHeader from '@/components/layout/OverviewHeader.vue'
import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import QualificationForm from '@/components/qualifications/organisms/QualificationForm.vue'
import AttachmentsSection from '@/components/qualifications/organisms/AttachmentsSection.vue'
import Button from 'primevue/button'
import { useToast } from 'primevue/usetoast'

const route = useRoute()
const router = useRouter()
const toast = useToast()

const qualificationId = computed(() => Number(route.params.id))

function handleSuccess(id: number) {
  toast.add({
    severity: 'success',
    summary: 'Erfolg',
    detail: 'Qualifikation wurde aktualisiert.',
    life: 3000
  })
  router.push(`/qualifications/${id}`)
}

function handleCancel() {
  if (qualificationId.value) {
    router.push(`/qualifications/${qualificationId.value}`)
  } else {
    router.push('/qualifications')
  }
}
</script>

<template>
  <AppPage class="edit-view">
    <OverviewHeader
      title="Qualifikation bearbeiten"
      subtitle="Passe die Details dieser Qualifikation an."
      :back-to="qualificationId ? `/qualifications/${qualificationId}` : '/qualifications'"
      back-label="Qualifikation"
    />

    <QualificationForm
      v-if="qualificationId"
      :qualification-id="qualificationId"
      @success="handleSuccess"
      @cancel="handleCancel"
    />

    <AttachmentsSection
      v-if="qualificationId"
      :source-id="qualificationId"
      source-type="qualification"
    />

    <div v-else class="invalid-state">
      <i class="pi pi-exclamation-triangle"></i>
      <p>Die Qualifikation konnte nicht gefunden werden.</p>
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

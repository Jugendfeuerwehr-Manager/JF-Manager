<template>
  <div class="settings-section flex flex-column gap-4">
    <ServiceSettingsForm
      v-if="settingsStore.canViewCategory('service')"
      :settings="settingsStore.service"
      :can-edit="settingsStore.canChangeCategory('service')"
      :saving="settingsStore.loading"
      @save="handleSave"
    />
    <ParticipationDefaultsCard />
    <StaffCirclesCard />
  </div>
</template>

<script setup lang="ts">
import { onMounted } from 'vue'
import { useToast } from 'primevue/usetoast'
import { useSettingsStore } from '@/stores/settings'
import ParticipationDefaultsCard from '../../molecules/ParticipationDefaultsCard.vue'
import ServiceSettingsForm from '../../molecules/ServiceSettingsForm.vue'
import StaffCirclesCard from '../../molecules/StaffCirclesCard.vue'
import type { ServiceSettings } from '@/types/settings'
import { getApiErrorMessage } from '@/utils/apiError'

const settingsStore = useSettingsStore()
const toast = useToast()

onMounted(async () => {
  if (!settingsStore.service && settingsStore.canViewCategory('service')) {
    try {
      await settingsStore.fetchCategorySettings('service')
    } catch (err) {
      toast.add({ severity: 'error', summary: 'Fehler', detail: getApiErrorMessage(err, 'Einstellungen konnten nicht geladen werden'), life: 8000 })
    }
  }
})

async function handleSave(data: Partial<ServiceSettings>) {
  try {
    await settingsStore.updateService(data)
    toast.add({ severity: 'success', summary: 'Erfolgreich', detail: 'Dienst Einstellungen gespeichert', life: 3000 })
  } catch (err) {
    toast.add({ severity: 'error', summary: 'Fehler', detail: getApiErrorMessage(err, 'Fehler beim Speichern'), life: 8000 })
  }
}
</script>

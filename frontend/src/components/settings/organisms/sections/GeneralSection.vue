<template>
  <div class="settings-section">
    <GeneralSettingsForm
      :settings="settingsStore.general"
      :can-edit="settingsStore.canChangeCategory('general')"
      :saving="settingsStore.loading"
      @save="handleSave"
    />
  </div>
</template>

<script setup lang="ts">
import { onMounted } from 'vue'
import { useToast } from 'primevue/usetoast'
import { useSettingsStore } from '@/stores/settings'
import GeneralSettingsForm from '../../molecules/GeneralSettingsForm.vue'
import type { GeneralSettings } from '@/types/settings'
import { applyBrandColor } from '@/theme/applyBrand'
import { getApiErrorMessage } from '@/utils/apiError'

const settingsStore = useSettingsStore()
const toast = useToast()

onMounted(async () => {
  if (!settingsStore.general) {
    try {
      await settingsStore.fetchCategorySettings('general')
    } catch (err) {
      toast.add({ severity: 'error', summary: 'Fehler', detail: getApiErrorMessage(err, 'Einstellungen konnten nicht geladen werden'), life: 8000 })
    }
  }
})

async function handleSave(data: Partial<GeneralSettings>) {
  try {
    await settingsStore.updateGeneral(data)
    if (data.brand_color) applyBrandColor(settingsStore.general?.brand_color ?? data.brand_color)
    toast.add({ severity: 'success', summary: 'Erfolgreich', detail: 'Allgemeine Einstellungen gespeichert', life: 3000 })
  } catch (err) {
    toast.add({ severity: 'error', summary: 'Fehler', detail: getApiErrorMessage(err, 'Fehler beim Speichern'), life: 8000 })
  }
}
</script>

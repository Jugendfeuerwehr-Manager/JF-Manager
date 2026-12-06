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

const settingsStore = useSettingsStore()
const toast = useToast()

onMounted(async () => {
  if (!settingsStore.general) {
    try {
      await settingsStore.fetchCategorySettings('general')
    } catch {
      toast.add({ severity: 'error', summary: 'Fehler', detail: 'Einstellungen konnten nicht geladen werden', life: 5000 })
    }
  }
})

async function handleSave(data: Partial<GeneralSettings>) {
  try {
    await settingsStore.updateGeneral(data)
    if (data.brand_color) applyBrandColor(settingsStore.general?.brand_color ?? data.brand_color)
    toast.add({ severity: 'success', summary: 'Erfolgreich', detail: 'Allgemeine Einstellungen gespeichert', life: 3000 })
  } catch {
    toast.add({ severity: 'error', summary: 'Fehler', detail: 'Fehler beim Speichern', life: 5000 })
  }
}
</script>

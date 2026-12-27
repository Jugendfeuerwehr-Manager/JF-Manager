<template>
  <div class="settings-section">
    <OidcSettingsForm
      :settings="settingsStore.oidc"
      :can-edit="settingsStore.canChangeCategory('oidc')"
      :saving="settingsStore.loading"
      @save="handleSave"
    />
  </div>
</template>

<script setup lang="ts">
import { onMounted } from 'vue'
import { useToast } from 'primevue/usetoast'
import { useSettingsStore } from '@/stores/settings'
import { getApiErrorMessage } from '@/utils/apiError'
import OidcSettingsForm from '../../molecules/OidcSettingsForm.vue'
import type { OIDCSettings } from '@/types/oidc'

const settingsStore = useSettingsStore()
const toast = useToast()

onMounted(async () => {
  if (!settingsStore.oidc) {
    try {
      await settingsStore.fetchCategorySettings('oidc')
    } catch (err) {
      toast.add({ severity: 'error', summary: 'Fehler', detail: getApiErrorMessage(err, 'Einstellungen konnten nicht geladen werden'), life: 8000 })
    }
  }
})

async function handleSave(data: Partial<OIDCSettings>) {
  try {
    await settingsStore.updateOidc(data)
    toast.add({ severity: 'success', summary: 'Erfolgreich', detail: 'OIDC Einstellungen gespeichert', life: 3000 })
  } catch (err) {
    toast.add({ severity: 'error', summary: 'Fehler', detail: getApiErrorMessage(err, 'Fehler beim Speichern'), life: 10000 })
  }
}
</script>

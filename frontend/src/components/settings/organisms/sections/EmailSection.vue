<template>
  <div class="settings-section">
    <EmailSettingsForm
      :settings="settingsStore.email"
      :can-edit="settingsStore.canChangeCategory('email')"
      :saving="settingsStore.loading"
      @save="handleSave"
    />
    <SMTPTestPanel :can-edit="settingsStore.canChangeCategory('email')" />
  </div>
</template>

<script setup lang="ts">
import { onMounted } from 'vue'
import { useToast } from 'primevue/usetoast'
import { useSettingsStore } from '@/stores/settings'
import EmailSettingsForm from '../../molecules/EmailSettingsForm.vue'
import SMTPTestPanel from '../../molecules/SMTPTestPanel.vue'
import type { EmailSettings } from '@/types/settings'
import { getApiErrorMessage } from '@/utils/apiError'

const settingsStore = useSettingsStore()
const toast = useToast()

onMounted(async () => {
  if (!settingsStore.email) {
    try {
      await settingsStore.fetchCategorySettings('email')
    } catch (err) {
      toast.add({ severity: 'error', summary: 'Fehler', detail: getApiErrorMessage(err, 'Einstellungen konnten nicht geladen werden'), life: 8000 })
    }
  }
})

async function handleSave(data: Partial<EmailSettings>) {
  try {
    await settingsStore.updateEmail(data)
    toast.add({ severity: 'success', summary: 'Erfolgreich', detail: 'E-Mail Einstellungen gespeichert', life: 3000 })
  } catch (err) {
    toast.add({ severity: 'error', summary: 'Fehler', detail: getApiErrorMessage(err, 'Fehler beim Speichern'), life: 8000 })
  }
}
</script>

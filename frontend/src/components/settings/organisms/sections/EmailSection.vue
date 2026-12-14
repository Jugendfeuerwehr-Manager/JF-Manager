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

const settingsStore = useSettingsStore()
const toast = useToast()

onMounted(async () => {
  if (!settingsStore.email) {
    try {
      await settingsStore.fetchCategorySettings('email')
    } catch {
      toast.add({ severity: 'error', summary: 'Fehler', detail: 'Einstellungen konnten nicht geladen werden', life: 5000 })
    }
  }
})

async function handleSave(data: Partial<EmailSettings>) {
  try {
    await settingsStore.updateEmail(data)
    toast.add({ severity: 'success', summary: 'Erfolgreich', detail: 'E-Mail Einstellungen gespeichert', life: 3000 })
  } catch {
    toast.add({ severity: 'error', summary: 'Fehler', detail: 'Fehler beim Speichern', life: 5000 })
  }
}
</script>

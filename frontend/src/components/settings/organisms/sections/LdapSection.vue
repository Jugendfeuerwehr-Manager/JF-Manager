<template>
  <div class="settings-section">
    <LdapSettingsForm
      :settings="settingsStore.ldap"
      :can-edit="settingsStore.canChangeCategory('ldap')"
      :saving="settingsStore.loading"
      @save="handleSave"
    />
  </div>
</template>

<script setup lang="ts">
import { onMounted } from 'vue'
import { useToast } from 'primevue/usetoast'
import { useSettingsStore } from '@/stores/settings'
import LdapSettingsForm from '../../molecules/LdapSettingsForm.vue'
import type { LdapSettings } from '@/types/settings'
import { getApiErrorMessage } from '@/utils/apiError'

const settingsStore = useSettingsStore()
const toast = useToast()

onMounted(async () => {
  if (!settingsStore.ldap) {
    try {
      await settingsStore.fetchCategorySettings('ldap')
    } catch (err) {
      toast.add({ severity: 'error', summary: 'Fehler', detail: getApiErrorMessage(err, 'Einstellungen konnten nicht geladen werden'), life: 8000 })
    }
  }
})

async function handleSave(data: Partial<LdapSettings>) {
  try {
    await settingsStore.updateLdap(data)
    toast.add({ severity: 'success', summary: 'Erfolgreich', detail: 'LDAP Einstellungen gespeichert', life: 3000 })
  } catch (err) {
    toast.add({ severity: 'error', summary: 'Fehler', detail: getApiErrorMessage(err, 'Fehler beim Speichern'), life: 8000 })
  }
}
</script>

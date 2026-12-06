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

const settingsStore = useSettingsStore()
const toast = useToast()

onMounted(async () => {
  if (!settingsStore.ldap) {
    try {
      await settingsStore.fetchCategorySettings('ldap')
    } catch {
      toast.add({ severity: 'error', summary: 'Fehler', detail: 'Einstellungen konnten nicht geladen werden', life: 5000 })
    }
  }
})

async function handleSave(data: Partial<LdapSettings>) {
  try {
    await settingsStore.updateLdap(data)
    toast.add({ severity: 'success', summary: 'Erfolgreich', detail: 'LDAP Einstellungen gespeichert', life: 3000 })
  } catch {
    toast.add({ severity: 'error', summary: 'Fehler', detail: 'Fehler beim Speichern', life: 5000 })
  }
}
</script>

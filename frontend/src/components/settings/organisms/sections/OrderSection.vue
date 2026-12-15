<template>
  <div class="settings-section">
    <OrderSettingsForm
      :settings="settingsStore.order"
      :can-edit="settingsStore.canChangeCategory('order')"
      :saving="settingsStore.loading"
      @save="handleSave"
    />
  </div>
</template>

<script setup lang="ts">
import { onMounted } from 'vue'
import { useToast } from 'primevue/usetoast'
import { useSettingsStore } from '@/stores/settings'
import OrderSettingsForm from '../../molecules/OrderSettingsForm.vue'
import type { OrderSettings } from '@/types/settings'

const settingsStore = useSettingsStore()
const toast = useToast()

onMounted(async () => {
  if (!settingsStore.order) {
    try {
      await settingsStore.fetchCategorySettings('order')
    } catch {
      toast.add({ severity: 'error', summary: 'Fehler', detail: 'Einstellungen konnten nicht geladen werden', life: 5000 })
    }
  }
})

async function handleSave(data: Partial<OrderSettings>) {
  try {
    await settingsStore.updateOrder(data)
    toast.add({ severity: 'success', summary: 'Erfolgreich', detail: 'Bestellungs-Einstellungen gespeichert', life: 3000 })
  } catch {
    toast.add({ severity: 'error', summary: 'Fehler', detail: 'Fehler beim Speichern', life: 5000 })
  }
}
</script>

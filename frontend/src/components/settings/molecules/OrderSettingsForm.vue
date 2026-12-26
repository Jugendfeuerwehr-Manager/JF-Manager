<template>
  <SettingsCategoryCard
    title="Bestellübersicht"
    description="Wohin JF-Manager Bestellungen meldet."
    icon="pi pi-shopping-cart"
  >
    <form ref="form" @submit.prevent="handleSubmit">
      <SettingsTextField
        v-model="formData.equipment_manager_email"
        label="Gerätewart E-Mail"
        field-id="equipment_manager_email"
        placeholder="geraetewart@example.com"
        help-text="E-Mail-Adresse des Gerätewarts für Bestellübersichten"
        :disabled="!canEdit"
      />
    </form>

    <template #footer v-if="successMessage">
      <Message severity="success" :closable="false">{{ successMessage }}</Message>
    </template>
  </SettingsCategoryCard>
</template>

<script setup lang="ts">
import { ref, reactive, computed, watch } from 'vue'
import Message from 'primevue/message'
import SettingsCategoryCard from '../atoms/SettingsCategoryCard.vue'
import SettingsTextField from '../atoms/SettingsTextField.vue'
import type { OrderSettings } from '@/types/settings'
import { useSettingsForm } from '@/composables/useSettingsForms'

interface Props {
  settings: OrderSettings | null
  canEdit: boolean
  saving?: boolean
}

interface Emits {
  (e: 'save', data: Partial<OrderSettings>): void
}

const props = withDefaults(defineProps<Props>(), {
  saving: false
})
const emit = defineEmits<Emits>()

const formData = reactive<OrderSettings>({
  equipment_manager_email: ''
})

const originalData = ref<OrderSettings | null>(null)
const successMessage = ref('')

watch(() => props.settings, (newSettings) => {
  if (newSettings) {
    formData.equipment_manager_email = newSettings.equipment_manager_email || ''
    originalData.value = { ...newSettings }
  }
}, { immediate: true })

const hasChanges = computed(() => {
  if (!originalData.value) return false
  return formData.equipment_manager_email !== originalData.value.equipment_manager_email
})

function handleSubmit() {
  const changes: Partial<OrderSettings> = {}
  
  if (formData.equipment_manager_email !== originalData.value?.equipment_manager_email) {
    changes.equipment_manager_email = formData.equipment_manager_email
  }
  
  if (Object.keys(changes).length > 0) {
    emit('save', changes)
  }
}

function handleCancel() {
  if (originalData.value) {
    formData.equipment_manager_email = originalData.value.equipment_manager_email || ''
  }
}

const form = ref<HTMLFormElement | null>(null)
useSettingsForm({ title: 'Bestellübersicht', dirty: () => props.canEdit && hasChanges.value, saving: () => props.saving, form, reset: handleCancel })
</script>

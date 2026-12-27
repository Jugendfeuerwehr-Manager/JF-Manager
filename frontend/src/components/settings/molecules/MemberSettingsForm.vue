<template>
  <SettingsCategoryCard
    title="Hinweis bei Fehlzeiten"
    description="Wann ein Ausrufezeichen am Mitglied erscheint."
    icon="pi pi-users"
  >
    <form ref="form" @submit.prevent="handleSubmit">
      <SettingsNumberField
        v-model="formData.alert_threshold"
        label="Ab so vielen Fehlzeiten"
        field-id="alert_threshold"
        :min="1"
        help-text="Bei dieser Zahl oder mehr erscheint der Hinweis"
        :disabled="!canEdit"
      />

      <SettingsNumberField
        v-model="formData.alert_threshold_last_entries"
        label="Betrachtete Dienste"
        field-id="alert_threshold_last_entries"
        :min="1"
        help-text="So viele der letzten Dienste zählen"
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
import SettingsNumberField from '../atoms/SettingsNumberField.vue'
import type { MemberSettings } from '@/types/settings'
import { useSettingsForm } from '@/composables/useSettingsForms'

interface Props {
  settings: MemberSettings | null
  canEdit: boolean
  saving?: boolean
}

interface Emits {
  (e: 'save', data: Partial<MemberSettings>): void
}

const props = withDefaults(defineProps<Props>(), {
  saving: false
})
const emit = defineEmits<Emits>()

const formData = reactive<MemberSettings>({
  alert_threshold: 3,
  alert_threshold_last_entries: 10
})

const originalData = ref<MemberSettings | null>(null)
const successMessage = ref('')

watch(() => props.settings, (newSettings) => {
  if (newSettings) {
    formData.alert_threshold = newSettings.alert_threshold || 3
    formData.alert_threshold_last_entries = newSettings.alert_threshold_last_entries || 10
    originalData.value = { ...newSettings }
  }
}, { immediate: true })

const hasChanges = computed(() => {
  if (!originalData.value) return false
  return (
    formData.alert_threshold !== originalData.value.alert_threshold ||
    formData.alert_threshold_last_entries !== originalData.value.alert_threshold_last_entries
  )
})

function handleSubmit() {
  const changes: Partial<MemberSettings> = {}
  
  if (formData.alert_threshold !== originalData.value?.alert_threshold) {
    changes.alert_threshold = formData.alert_threshold
  }
  if (formData.alert_threshold_last_entries !== originalData.value?.alert_threshold_last_entries) {
    changes.alert_threshold_last_entries = formData.alert_threshold_last_entries
  }
  
  if (Object.keys(changes).length > 0) {
    emit('save', changes)
  }
}

function handleCancel() {
  if (originalData.value) {
    formData.alert_threshold = originalData.value.alert_threshold || 3
    formData.alert_threshold_last_entries = originalData.value.alert_threshold_last_entries || 10
  }
}

const form = ref<HTMLFormElement | null>(null)
useSettingsForm({ title: 'Fehlzeiten-Hinweis', dirty: () => props.canEdit && hasChanges.value, saving: () => props.saving, form, reset: handleCancel })
</script>

<template>
  <SettingsRow :label="label" :field-id="fieldId" :help-text="helpText" compact>
    <ToggleSwitch
      v-model="internalValue"
      :input-id="fieldId"
      :disabled="disabled"
      :aria-describedby="helpText ? `${fieldId}-help` : undefined"
      @change="handleChange"
    />
  </SettingsRow>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import ToggleSwitch from 'primevue/toggleswitch'
import SettingsRow from './SettingsRow.vue'

interface Props {
  modelValue: boolean
  label: string
  fieldId: string
  helpText?: string
  disabled?: boolean
}

interface Emits {
  (e: 'update:modelValue', value: boolean): void
  (e: 'change', value: boolean): void
}

const props = defineProps<Props>()
const emit = defineEmits<Emits>()

const internalValue = computed({
  get: () => props.modelValue,
  set: (value: boolean) => emit('update:modelValue', value)
})

function handleChange() {
  emit('change', internalValue.value)
}
</script>

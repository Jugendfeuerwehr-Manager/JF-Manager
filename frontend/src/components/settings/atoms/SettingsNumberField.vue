<template>
  <SettingsRow :label="label" :field-id="fieldId" :help-text="helpText" :error-message="errorMessage" :required="required" compact>
    <InputNumber
      v-model="internalValue"
      :input-id="fieldId"
      :placeholder="placeholder"
      :disabled="disabled"
      :min="min"
      :max="max"
      :use-grouping="false"
      :input-style="{ width: '6.5rem' }"
      @blur="handleBlur"
    />
  </SettingsRow>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import InputNumber from 'primevue/inputnumber'
import SettingsRow from './SettingsRow.vue'

interface Props {
  modelValue: number | null
  label: string
  fieldId: string
  placeholder?: string
  helpText?: string
  required?: boolean
  disabled?: boolean
  errorMessage?: string
  min?: number
  max?: number
}

interface Emits {
  (e: 'update:modelValue', value: number | null): void
  (e: 'blur'): void
}

const props = defineProps<Props>()
const emit = defineEmits<Emits>()

const internalValue = computed({
  get: () => props.modelValue,
  set: (value: number | null) => emit('update:modelValue', value)
})

function handleBlur() {
  emit('blur')
}
</script>

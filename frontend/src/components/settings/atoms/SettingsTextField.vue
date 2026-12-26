<template>
  <SettingsRow :label="label" :field-id="fieldId" :help-text="helpText" :error-message="errorMessage" :required="required">
    <InputText
      :id="fieldId"
      v-model="internalValue"
      :type="type"
      :placeholder="placeholder"
      :disabled="disabled"
      :autocomplete="type === 'password' ? 'new-password' : undefined"
      class="w-full"
      :aria-describedby="helpText ? `${fieldId}-help` : undefined"
      @blur="handleBlur"
    />
  </SettingsRow>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import InputText from 'primevue/inputtext'
import SettingsRow from './SettingsRow.vue'

interface Props {
  modelValue: string
  label: string
  fieldId: string
  placeholder?: string
  helpText?: string
  required?: boolean
  disabled?: boolean
  errorMessage?: string
  type?: 'text' | 'password' | 'email' | 'url'
}

interface Emits {
  (e: 'update:modelValue', value: string): void
  (e: 'blur'): void
}

const props = withDefaults(defineProps<Props>(), { type: 'text' })
const emit = defineEmits<Emits>()

const internalValue = computed({
  get: () => props.modelValue,
  set: (value: string) => emit('update:modelValue', value)
})

function handleBlur() {
  emit('blur')
}
</script>

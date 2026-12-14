<template>
  <div class="settings-field">
    <label :for="fieldId">
      {{ label }}
      <span v-if="required" class="settings-field__required" aria-hidden="true">*</span>
    </label>
    <InputText
      :id="fieldId"
      v-model="internalValue"
      :placeholder="placeholder"
      :disabled="disabled"
      class="w-full"
      @blur="handleBlur"
    />
    <small v-if="helpText" class="settings-field__help">{{ helpText }}</small>
    <small v-if="errorMessage" class="settings-field__error" role="alert">{{ errorMessage }}</small>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import InputText from 'primevue/inputtext'

interface Props {
  modelValue: string
  label: string
  fieldId: string
  placeholder?: string
  helpText?: string
  required?: boolean
  disabled?: boolean
  errorMessage?: string
}

interface Emits {
  (e: 'update:modelValue', value: string): void
  (e: 'blur'): void
}

const props = defineProps<Props>()
const emit = defineEmits<Emits>()

const internalValue = computed({
  get: () => props.modelValue,
  set: (value: string) => emit('update:modelValue', value)
})

function handleBlur() {
  emit('blur')
}
</script>

<style scoped>
/* Same field look as the member, parent and service forms. */
.settings-field {
  display: flex;
  flex-direction: column;
  gap: 6px;
  min-width: 0;
  margin-bottom: var(--jf-space-2);
}

.settings-field label {
  font-size: var(--jf-text-sm);
  font-weight: var(--jf-weight-semibold);
  color: var(--jf-color-text);
}

.settings-field__required {
  color: var(--jf-color-danger);
}

.settings-field__help {
  font-size: var(--jf-text-xs);
  color: var(--jf-color-text-muted);
}

.settings-field__error {
  font-size: var(--jf-text-xs);
  color: var(--jf-color-danger);
}
</style>

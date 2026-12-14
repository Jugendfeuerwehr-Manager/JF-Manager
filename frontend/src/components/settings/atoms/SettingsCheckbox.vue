<template>
  <div class="settings-check">
    <Checkbox
      :input-id="fieldId"
      v-model="internalValue"
      :binary="true"
      :disabled="disabled"
      @change="handleChange"
    />
    <div class="settings-check__text">
      <label :for="fieldId">{{ label }}</label>
      <small v-if="helpText" class="settings-check__help">{{ helpText }}</small>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import Checkbox from 'primevue/checkbox'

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

<style scoped>
.settings-check {
  display: flex;
  align-items: flex-start;
  gap: var(--jf-space-1);
  margin-bottom: var(--jf-space-2);
}

.settings-check__text {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
}

.settings-check label {
  font-size: var(--jf-text-sm);
  font-weight: var(--jf-weight-semibold);
}

.settings-check__help {
  font-size: var(--jf-text-xs);
  color: var(--jf-color-text-muted);
}
</style>

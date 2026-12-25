<template>
  <div class="state-choice" role="radiogroup" aria-label="Zustand der Qualifikation">
    <template v-for="option in QUALIFICATION_OPTIONS" :key="option.value">
      <label class="state-choice__option">
        <RadioButton :model-value="state" :value="option.value" :name="`state-${name}`" @update:model-value="emit('change', $event, days)" />
        <span>{{ option.label }}</span>
      </label>
      <template v-if="option.value === 'expiring' && state === 'expiring'">
        <label class="state-choice__days">
          <span>In den nächsten</span>
          <InputText
            :model-value="draft"
            type="number"
            inputmode="numeric"
            min="1"
            :max="MAX_EXPIRING_DAYS"
            aria-label="Anzahl der Tage"
            :invalid="!valid"
            @update:model-value="setDays($event ?? '')"
          />
          <span>Tagen</span>
        </label>
        <small v-if="!valid" class="state-choice__error" role="alert">Bitte 1 bis {{ MAX_EXPIRING_DAYS }} Tage angeben.</small>
      </template>
    </template>
  </div>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import InputText from 'primevue/inputtext'
import RadioButton from 'primevue/radiobutton'
import { EXPIRING_DAYS, MAX_EXPIRING_DAYS, QUALIFICATION_OPTIONS } from '@/utils/memberColumns'

const props = defineProps<{ name: string; state: string; days?: string }>()
const emit = defineEmits<{ change: [state: string, days: string | undefined] }>()

const draft = ref(props.days ?? String(EXPIRING_DAYS))
const valid = computed(() => /^\d{1,3}$/.test(draft.value) && Number(draft.value) >= 1 && Number(draft.value) <= MAX_EXPIRING_DAYS)

/** Half-typed numbers stay here; only usable ones reach the filter. */
function setDays(value: string) {
  draft.value = String(value)
  if (valid.value) emit('change', 'expiring', String(Number(draft.value)))
}
</script>

<style scoped>
.state-choice {
  display: flex;
  flex-direction: column;
}

.state-choice__option,
.state-choice__days {
  display: flex;
  align-items: center;
  gap: var(--jf-space-1);
  min-height: var(--jf-touch-target);
  padding: 0 var(--jf-space-0-5);
}

.state-choice__option {
  border-radius: var(--jf-radius-sm);
  cursor: pointer;
}

.state-choice__option:hover {
  background: var(--surface-hover);
}

.state-choice__days {
  /* Under the text of its option. */
  padding-left: var(--jf-space-4);
}

.state-choice__days :deep(input) {
  width: 5rem;
  min-height: var(--jf-touch-target);
}

.state-choice__error {
  color: var(--jf-color-danger);
}
</style>

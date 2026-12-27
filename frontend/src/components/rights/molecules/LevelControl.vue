<template>
  <div class="level-control" role="group" :aria-label="label" :style="{ '--steps': levels.length }">
    <button
      v-for="option in levels"
      :key="option"
      type="button"
      :aria-pressed="option === level"
      :disabled="disabled"
      @click="emit('select', option)"
    >
      <LevelIcons :level="option" />
      <span>{{ LEVEL_LABELS[option] }}</span>
    </button>
  </div>
</template>

<script setup lang="ts">
import LevelIcons from '@/components/rights/atoms/LevelIcons.vue'
import { LEVEL_LABELS, type RightsLevel, type SelectedLevel } from '@/utils/permissionMatrix'

interface Props {
  level: SelectedLevel
  levels: RightsLevel[]
  label: string
  disabled?: boolean
}

withDefaults(defineProps<Props>(), { disabled: false })
const emit = defineEmits<{ select: [level: RightsLevel] }>()
</script>

<style scoped>
.level-control { display: grid; grid-template-columns: repeat(var(--steps), minmax(0, 1fr)); width: 100%; max-width: calc(var(--steps) * 6.75rem); border: 1px solid var(--p-form-field-border-color); border-radius: var(--jf-radius-md); background: var(--jf-color-card); overflow: hidden; }
button { display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 4px; min-width: 0; min-height: 3.25rem; padding: 4px 2px; border: 0; background: transparent; color: var(--jf-color-text); font: inherit; font-size: var(--jf-text-xs); font-weight: var(--jf-weight-semibold); cursor: pointer; }
button + button { border-left: 1px solid var(--jf-color-border); }
button:hover:not(:disabled) { background: var(--surface-hover); }
button[aria-pressed='true'] { background: var(--jf-color-selected); color: var(--jf-color-selected-text); box-shadow: inset 0 -3px 0 var(--jf-color-primary); }
button:disabled { cursor: default; }
button:focus-visible { outline: var(--jf-focus-ring); outline-offset: -2px; }
</style>

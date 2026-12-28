<script setup lang="ts">
/** "Weitere Aktionen": a menu of large rows from the bottom edge on a phone. On a computer use PrimeVue's Menu. */
import AppDialog from './AppDialog.vue'

export interface SheetAction {
  key: string
  label: string
  icon: string
  danger?: boolean
  command: () => void
}

defineProps<{ title: string, actions: SheetAction[] }>()
const visible = defineModel<boolean>('visible', { default: false })

function run(action: SheetAction) {
  visible.value = false
  action.command()
}
</script>

<template>
  <AppDialog v-model:visible="visible" kind="short" :header="title" :style="{ width: '24rem' }">
    <ul class="action-sheet">
      <li v-for="action in actions" :key="action.key">
        <button type="button" :class="{ danger: action.danger }" @click="run(action)">
          <i :class="action.icon" aria-hidden="true"></i>{{ action.label }}
        </button>
      </li>
    </ul>
  </AppDialog>
</template>

<style scoped>
.action-sheet { margin: 0; padding: 0; list-style: none; }
button { display: flex; align-items: center; gap: var(--jf-space-2); width: 100%; min-height: 52px; padding: 0 var(--jf-space-0-5); border: 0; border-radius: var(--jf-radius-sm); background: transparent; color: var(--jf-color-text); font: inherit; font-weight: var(--jf-weight-semibold); text-align: left; cursor: pointer; }
button:hover { background: var(--surface-hover); }
button:focus-visible { outline: var(--jf-focus-ring); outline-offset: -2px; }
.danger { color: var(--jf-color-danger); }
</style>

<template>
  <span class="initials" :class="{ 'initials--large': large }" aria-hidden="true">{{ initialsOf(name) }}</span>
</template>

<script setup lang="ts">
import { initialsOf } from '@/utils/personLabels'

withDefaults(defineProps<{ name: string; large?: boolean }>(), { large: false })
</script>

<style scoped>
.initials { display: inline-flex; align-items: center; justify-content: center; flex-shrink: 0; width: 2.25rem; height: 2.25rem; border-radius: var(--jf-radius-md); background: var(--jf-color-selected); color: var(--jf-color-selected-text); font-size: var(--jf-text-sm); font-weight: var(--jf-weight-bold); }
.initials--large { width: 3.5rem; height: 3.5rem; border-radius: var(--jf-radius-lg); font-size: var(--jf-text-lg); }
</style>

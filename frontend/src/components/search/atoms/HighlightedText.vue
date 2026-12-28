<template>
  <span><template v-for="(part, index) in parts" :key="index"><mark v-if="part.hit">{{ part.text }}</mark><template v-else>{{ part.text }}</template></template></span>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { highlightParts } from '@/utils/searchText'

const props = defineProps<{ text: string; query: string }>()
const parts = computed(() => highlightParts(props.text, props.query))
</script>

<style scoped>
mark { border-radius: 3px; background: var(--jf-color-warning-surface); color: inherit; text-decoration: underline; text-decoration-color: var(--jf-color-warning); text-underline-offset: 3px; }
</style>

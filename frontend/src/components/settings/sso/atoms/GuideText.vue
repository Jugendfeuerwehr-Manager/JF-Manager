<!-- Text from providerGuides.ts: `**name**` and `` `value` `` without raw HTML. -->
<script setup lang="ts">
import { computed } from 'vue'

const props = defineProps<{ text: string }>()

const parts = computed(() =>
  props.text.split(/(\*\*[^*]+\*\*|`[^`]+`)/).filter(Boolean).map((part) => {
    if (part.startsWith('**')) return { tag: 'strong', text: part.slice(2, -2) }
    if (part.startsWith('`')) return { tag: 'code', text: part.slice(1, -1) }
    return { tag: 'span', text: part }
  }),
)
</script>

<template>
  <span><component :is="part.tag" v-for="(part, index) in parts" :key="index">{{ part.text }}</component></span>
</template>

<style scoped>
code { overflow-wrap: anywhere; }
</style>

<script setup lang="ts" generic="T extends string">
/** One card per group with its most important number; choosing a card shows the people below. */
export interface AudienceCard<K> { key: K, title: string, value: number, unit: string, note: string, pending: boolean }

defineProps<{ cards: AudienceCard<T>[], modelValue: T }>()
const emit = defineEmits<{ 'update:modelValue': [key: T] }>()
</script>

<template>
  <div class="audience" role="group" aria-label="Personengruppe">
    <component
      :is="cards.length > 1 ? 'button' : 'div'"
      v-for="card in cards"
      :key="card.key"
      class="audience__card"
      :type="cards.length > 1 ? 'button' : undefined"
      :aria-pressed="cards.length > 1 ? modelValue === card.key : undefined"
      :data-audience="card.key"
      @click="cards.length > 1 && emit('update:modelValue', card.key)"
    >
      <span class="audience__title">{{ card.title }}</span>
      <span class="audience__value"><strong>{{ card.value }}</strong> {{ card.unit }}</span>
      <span class="audience__open" :class="{ 'audience__open--some': card.pending }">{{ card.note }}</span>
    </component>
  </div>
</template>

<style scoped>
.audience { display: grid; grid-template-columns: repeat(auto-fit, minmax(9rem, 1fr)); gap: var(--jf-space-1); }
.audience__card { display: grid; gap: 2px; min-width: 0; padding: var(--jf-space-1-5); border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-lg); background: var(--jf-color-card); color: var(--jf-color-text); font: inherit; text-align: left; }
button.audience__card { cursor: pointer; }
button.audience__card:hover { border-color: var(--jf-color-primary); }
.audience__card[aria-pressed='true'] { border-color: var(--jf-color-primary); box-shadow: inset 0 0 0 1px var(--jf-color-primary); }
.audience__card:focus-visible { outline: var(--jf-focus-ring); outline-offset: 2px; }
.audience__title { font-weight: var(--jf-weight-semibold); }
.audience__card[aria-pressed='true'] .audience__title { color: var(--jf-color-primary); }
.audience__value { color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); }
.audience__value strong { color: var(--jf-color-text); font-size: var(--jf-text-xl); font-variant-numeric: tabular-nums; }
.audience__open { color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); }
.audience__open--some { color: var(--jf-color-warning); font-weight: var(--jf-weight-semibold); }
</style>

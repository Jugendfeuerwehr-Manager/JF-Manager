<template>
  <nav class="md-nav" aria-label="Stammdaten">
    <RouterLink
      v-for="item in items"
      :key="item.label"
      :to="item.to"
      class="md-nav__item"
      :class="{ 'is-active': item.active }"
      :aria-current="item.active ? 'page' : undefined"
    >
      <span class="md-nav__label">{{ item.label }}</span>
      <span class="md-nav__hint">{{ item.hint }}</span>
    </RouterLink>
  </nav>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { RouterLink, useRoute } from 'vue-router'

const route = useRoute()
const items = computed(() => [
  { label: 'Gerätegruppen', hint: 'Namen und Reihenfolge', to: { name: 'equipment-groups' }, active: route.name === 'equipment-groups' },
  { label: 'Prüfarten', hint: 'Intervalle und Prüfvorlagen', to: { name: 'equipment-inspection-types' }, active: route.name === 'equipment-inspection-types' },
  { label: 'Artikel', hint: 'Basisdaten vieler Stücke', to: { name: 'equipment-articles' }, active: route.name === 'equipment-articles' },
  { label: 'Auswahllisten', hint: 'Bezeichnungen, Typen, Gründe', to: { name: 'equipment-value-lists' }, active: route.name === 'equipment-value-lists' },
  { label: 'Lagerplätze', hint: 'Wo Stücke liegen', to: { name: 'equipment-rooms' }, active: route.name === 'equipment-rooms' },
  { label: 'Rechte je Gerätegruppe', hint: 'Ansehen, prüfen, verwalten', to: { name: 'roles' }, active: false },
  { label: 'Nachweisarten', hint: 'Lehrgänge, Abzeichen – unter Qualifikationen', to: { name: 'qualification-types' }, active: false },
])
</script>

<style scoped>
.md-nav { display: grid; gap: 2px; align-content: start; }
.md-nav__item { display: grid; gap: 2px; padding: var(--jf-space-1) var(--jf-space-1-5); border-radius: var(--jf-radius-md); color: var(--jf-color-text); text-decoration: none; }
.md-nav__item:hover { background: var(--surface-hover); }
.md-nav__item:focus-visible { outline: var(--jf-focus-ring); }
.md-nav__item.is-active { background: var(--jf-color-selected); color: var(--jf-color-selected-text, var(--jf-color-primary)); }
.md-nav__label { font-size: var(--jf-text-sm); font-weight: var(--jf-weight-semibold); }
.md-nav__hint { font-size: var(--jf-text-xs); color: var(--jf-color-text-muted); }
</style>

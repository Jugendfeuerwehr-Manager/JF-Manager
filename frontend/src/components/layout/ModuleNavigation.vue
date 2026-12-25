<template>
  <nav aria-label="Alle Module" class="module-navigation">
    <label class="nav-search"><i class="pi pi-search" aria-hidden="true"></i><input v-model="search" type="search" placeholder="Modul finden …" aria-label="Module durchsuchen" /></label>
    <section v-for="section in visibleSections" :key="section.label" class="nav-section">
      <h2>{{ section.label }}</h2>
      <router-link v-for="item in section.items" :key="item.to" :to="item.to" class="nav-link" :class="{ active: isActive(item.to) }" :aria-current="isActive(item.to) ? 'page' : undefined" @click="$emit('navigate')">
        <!-- The number is shown visually; screen readers hear the sentence inside the label, so the
             name reads "Portal, 1 offener Antrag" without a gap before the comma. -->
        <i :class="item.icon" aria-hidden="true"></i><span>{{ item.label }}<span v-if="countSentence(item.to)" class="sr-only">{{ countSentence(item.to) }}</span></span>
        <span v-if="item.to === '/eingang' && inbox.counts.total > 0" class="nav-badge" aria-hidden="true">{{ inbox.counts.total }}</span>
        <span v-if="item.to === '/ich/dienste' && duties.openCount > 0" class="nav-badge" aria-hidden="true">{{ duties.openCount }}</span>
        <span v-if="item.to === '/portal-verwaltung' && requestCount > 0" class="nav-badge" aria-hidden="true">{{ requestCount }}</span>
      </router-link>
    </section>
    <p v-if="!visibleSections.length" class="nav-empty">Kein passendes Modul gefunden.</p>
  </nav>
</template>
<script setup lang="ts">
import { computed, ref, onMounted } from 'vue'
import { useRoute } from 'vue-router'
import { useDutiesStore } from '@/stores/duties'
import { useInboxStore } from '@/stores/inbox'
import { openAnswersText } from '@/utils/duties'
import { useClientConfiguration } from '@/composables/useClientConfiguration'
import { useModuleNavigation } from '@/composables/useModuleNavigation'
defineEmits<{ navigate: [] }>()
const { refresh } = useClientConfiguration()
onMounted(() => { void refresh().catch(() => { /* Existing labels remain usable when offline. */ }) })
const route = useRoute()
const { sections } = useModuleNavigation()
const inbox = useInboxStore()
const duties = useDutiesStore()
const search = ref('')
const requestCount = computed(() => inbox.counts.by_category?.requests ?? 0)
const visibleSections = computed(() => sections.value
  .map(section => ({ ...section, items: section.items.filter(item => item.label.toLocaleLowerCase('de').includes(search.value.trim().toLocaleLowerCase('de'))) }))
  .filter(section => section.items.length))

function isActive(target: string) { return route.path === target || (target !== '/' && route.path.startsWith(`${target}/`)) }

function countSentence(to: string): string {
  if (to === '/eingang' && inbox.counts.total > 0) return `, ${inbox.counts.total} offen`
  if (to === '/ich/dienste' && duties.openCount > 0) return `, ${openAnswersText(duties.openCount)}`
  if (to === '/portal-verwaltung' && requestCount.value > 0) {
    return `, ${requestCount.value} ${requestCount.value === 1 ? 'offener Antrag' : 'offene Anträge'}`
  }
  return ''
}
</script>
<style scoped>
.module-navigation { padding: var(--jf-space-2) var(--jf-space-1-5); }
.nav-search { display: flex; align-items: center; gap: var(--jf-space-1); min-height: var(--jf-touch-target); padding: 0 var(--jf-space-1-5); border: 1px solid var(--p-form-field-border-color); border-radius: var(--jf-radius-md); background: var(--p-form-field-background); color: var(--jf-color-text-muted); margin-bottom: var(--jf-space-3); }
.nav-search input { background: transparent; border: 0; color: var(--jf-color-text); width: 100%; min-width: 0; font: inherit; font-size: var(--jf-text-sm); }
.nav-search input::placeholder { color: var(--p-form-field-placeholder-color); }
.nav-search:focus-within { outline: var(--jf-focus-ring); outline-offset: 2px; }
.nav-search input:focus { outline: 0; }
.nav-section + .nav-section { margin-top: var(--jf-space-3); }
h2 { margin: 0 var(--jf-space-1-5) var(--jf-space-1); color: var(--jf-color-text-muted); text-transform: uppercase; font-size: var(--jf-text-xs); letter-spacing: 0.08em; font-weight: var(--jf-weight-bold); }
.nav-link { position: relative; display: flex; align-items: center; gap: var(--jf-space-1-5); min-height: var(--jf-touch-target); padding: 0 var(--jf-space-1-5); border-radius: var(--jf-radius-md); text-decoration: none; color: var(--jf-color-text); font-size: var(--jf-text-sm); font-weight: var(--jf-weight-medium); transition: background-color var(--jf-duration); }
.nav-link + .nav-link { margin-top: 2px; }
.nav-link i { width: 18px; text-align: center; color: var(--jf-color-text-muted); }
.nav-link:hover { background: var(--surface-hover); }
.nav-link.active { background: var(--jf-color-selected); color: var(--jf-color-selected-text); font-weight: var(--jf-weight-semibold); }
.nav-link.active::before { content: ''; position: absolute; left: 0; top: 10px; bottom: 10px; width: 3px; border-radius: 0 3px 3px 0; background: var(--jf-color-primary); }
.nav-link.active i { color: var(--jf-color-primary); }
.nav-link:focus-visible { outline: var(--jf-focus-ring); outline-offset: -2px; }
.nav-badge { margin-left: auto; min-width: 22px; height: 22px; padding: 0 6px; border-radius: 11px; display: inline-flex; align-items: center; justify-content: center; background: var(--jf-color-primary); color: var(--jf-color-on-primary); font-size: var(--jf-text-xs); font-weight: var(--jf-weight-bold); }
.sr-only { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); white-space: nowrap; }
.nav-empty { color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); padding: var(--jf-space-1); }
</style>

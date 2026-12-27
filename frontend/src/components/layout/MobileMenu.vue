<template>
  <nav id="mobile-menu" ref="root" class="mobile-menu" aria-label="Alle Bereiche" tabindex="-1" @keydown.esc="emit('close')">
    <section v-for="area in choices" :key="area.id" :data-area="area.id" :aria-labelledby="`menu-${area.id}`">
      <h2 :id="`menu-${area.id}`" class="heading" :class="{ 'heading--here': area.id === activeArea?.id }">
        <i :class="area.icon" aria-hidden="true"></i>{{ area.label }}<span v-if="area.id === activeArea?.id" class="here">Du bist hier</span>
      </h2>
      <div class="modules">
        <router-link v-for="item in area.items" :key="item.to" :to="item.to" class="module" :aria-current="item.to === activeItem?.to ? 'page' : undefined" @click="emit('close')">
          <i :class="item.icon" aria-hidden="true"></i>
          <span class="module__label">{{ area.items.length > 1 ? item.pageLabel ?? item.label : item.label }}<span v-if="countOf(item.to).value" class="sr-only">{{ countOf(item.to).text }}</span></span>
          <span v-if="countOf(item.to).value" class="nav-badge" aria-hidden="true">{{ countOf(item.to).value }}</span>
        </router-link>
      </div>
    </section>
    <section aria-labelledby="menu-app">
      <h2 id="menu-app" class="heading" :class="{ 'heading--here': inSettings }"><i class="pi pi-cog" aria-hidden="true"></i>Einstellungen<span v-if="inSettings" class="here">Du bist hier</span></h2>
      <div class="modules">
        <router-link :to="settingsItem.to" class="module" :aria-current="inSettings ? 'page' : undefined" @click="emit('close')">
          <i :class="settingsItem.icon" aria-hidden="true"></i><span class="module__label">{{ settingsItem.to === '/settings' ? 'Alle Einstellungen' : settingsItem.label }}</span>
        </router-link>
        <button v-if="choices.length" type="button" class="module" aria-haspopup="dialog" @click="emit('customize')">
          <i class="pi pi-star" aria-hidden="true"></i><span class="module__label">Mittlere Taste wählen</span>
        </button>
      </div>
    </section>
  </nav>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import { useModuleNavigation } from '@/composables/useModuleNavigation'
import { useNavigationCounts } from '@/composables/useNavigationCounts'
import { useQuickModule } from '@/composables/useQuickModule'

/**
 * Menu on phones: every module of every area on one level. It opens at the current area, so it
 * answers "where am I" and "what else is there" without a second step.
 */
const emit = defineEmits<{ close: []; customize: [] }>()
const route = useRoute()
const { settingsItem, activeItem, activeArea } = useModuleNavigation()
// Start and inbox stand in the bottom bar below the menu.
const { choices } = useQuickModule()
const { countOf } = useNavigationCounts()

const root = ref<HTMLElement | null>(null)
const inSettings = computed(() => route.path === '/settings' || route.path.startsWith('/settings/'))

onMounted(() => {
  if (!root.value) return
  const here = root.value.querySelector<HTMLElement>(`[data-area="${activeArea.value?.id ?? ''}"]`)
  if (here) root.value.scrollTop = here.offsetTop
  root.value.focus({ preventScroll: true })
})
</script>

<style scoped>
.mobile-menu { position: fixed; inset: var(--mobile-bar-height) 0 calc(61px + env(safe-area-inset-bottom, 0px)); z-index: 950; overflow-y: auto; overscroll-behavior: contain; padding: 0 var(--jf-space-2) var(--jf-space-3); background: var(--jf-color-ground); animation: menu-in var(--jf-duration) var(--jf-ease-out); }
.mobile-menu:focus { outline: none; }
.heading { position: sticky; top: 0; z-index: 1; display: flex; align-items: center; gap: var(--jf-space-1); min-height: 48px; margin: 0; padding-top: var(--jf-space-0-5); background: var(--jf-color-ground); color: var(--jf-color-text); font-size: var(--jf-text-md); font-weight: var(--jf-weight-bold); line-height: var(--jf-leading-tight); }
.heading i { color: var(--jf-color-text-muted); font-size: 1.125rem; }
.heading--here i { color: var(--jf-color-primary); }
.here { margin-left: auto; color: var(--jf-color-selected-text); font-size: 0.8125rem; font-weight: var(--jf-weight-semibold); }
.modules { display: grid; grid-template-columns: repeat(auto-fill, minmax(min(10rem, 100%), 1fr)); gap: var(--jf-space-1); padding-bottom: var(--jf-space-1-5); }
.module { display: flex; align-items: center; gap: 10px; min-width: 0; min-height: 52px; padding: 6px 10px; border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-lg); background: var(--jf-color-card); color: var(--jf-color-text); font: inherit; font-size: 0.9375rem; font-weight: var(--jf-weight-medium); line-height: var(--jf-leading-tight); text-align: left; text-decoration: none; cursor: pointer; }
.module i { flex: none; width: 22px; color: var(--jf-color-primary); font-size: 1.25rem; text-align: center; }
.module__label { min-width: 0; overflow-wrap: anywhere; hyphens: auto; }
.module[aria-current] { border-color: var(--jf-color-primary); background: var(--jf-color-selected); color: var(--jf-color-selected-text); font-weight: var(--jf-weight-bold); }
.module:focus-visible { outline: var(--jf-focus-ring); outline-offset: 2px; }
.nav-badge { flex: none; margin-left: auto; min-width: 22px; height: 22px; padding: 0 6px; border-radius: 11px; display: inline-flex; align-items: center; justify-content: center; background: var(--jf-color-primary); color: var(--jf-color-on-primary); font-size: var(--jf-text-xs); font-weight: var(--jf-weight-bold); }
.sr-only { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); white-space: nowrap; }
@keyframes menu-in { from { opacity: 0; transform: translateY(8px); } }
@media (prefers-reduced-motion: reduce) { .mobile-menu { animation: none; } }
</style>

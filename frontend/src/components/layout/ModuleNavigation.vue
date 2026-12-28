<template>
  <nav aria-label="Bereiche" class="module-navigation" :class="{ 'module-navigation--narrow': narrow }" @pointermove="flyout.track" @pointerleave="flyout.leave">
    <div ref="list" class="areas">
      <template v-for="(area, index) in areas" :key="area.id">
        <div v-if="index === firstWork" class="divider"></div>
        <router-link
          :to="area.items[0]!.to"
          class="area"
          :class="{ 'area--open': isOpen(area), 'area--active': area.id === activeArea?.id && !isOpen(area), 'area--peek': flyoutOpen === area.id }"
          :aria-current="area.id === activeArea?.id && area.items.length === 1 ? 'page' : undefined"
          :title="narrow ? nameOf(area) : undefined"
          @click="onArea(area)"
          @pointerenter="flyout.enter($event, hasFlyout(area) ? area.id : '')"
        >
          <!-- The number is shown visually; screen readers hear the sentence inside the label, so the
               name reads "Eingang, 1 offen" without a gap before the comma. -->
          <i :class="area.icon" aria-hidden="true"></i><span class="area__label">{{ nameOf(area) }}<span v-if="!isOpen(area) && countOfArea(area.items).value" class="sr-only">{{ countOfArea(area.items).text }}</span></span>
          <span v-if="!isOpen(area) && countOfArea(area.items).value" class="nav-badge" aria-hidden="true">{{ countOfArea(area.items).value }}</span>
        </router-link>
        <NavigationPages v-if="isOpen(area)" class="pages" :items="area.items" :active="activeItem" />
      </template>
    </div>
    <div class="footer">
      <router-link :to="settingsItem.to" class="area" :class="{ 'area--active': inSettings }" :aria-current="inSettings ? 'page' : undefined" :title="narrow ? settingsItem.label : undefined" @click="flyout.close(); emit('navigate')">
        <i :class="settingsItem.icon" aria-hidden="true"></i><span class="area__label">{{ settingsItem.label }}</span>
      </router-link>
      <button type="button" class="width-toggle" :aria-label="narrow ? 'Leiste breit machen' : 'Leiste schmal machen'" @click="toggleWidth">
        <i :class="narrow ? 'pi pi-angle-double-right' : 'pi pi-angle-double-left'" aria-hidden="true"></i>
      </button>
    </div>
    <div v-if="flyoutArea" ref="panel" class="flyout" :style="{ top: `${flyoutTop}px` }" @pointerenter="flyout.stay">
      <p class="flyout__title">{{ flyoutArea.label }}</p>
      <NavigationPages :items="flyoutArea.items" :active="activeItem" @navigate="flyout.close(); emit('navigate')" />
    </div>
  </nav>
</template>

<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import NavigationPages from './NavigationPages.vue'
import { useClientConfiguration } from '@/composables/useClientConfiguration'
import { useHoverFlyout } from '@/composables/useHoverFlyout'
import { useModuleNavigation, type NavArea } from '@/composables/useModuleNavigation'
import { useNavigationCounts } from '@/composables/useNavigationCounts'
import { useSidebarWidth } from '@/composables/useSidebarWidth'

/** Desktop navigation: one line per area; the pages of the open area stand below it. */
const emit = defineEmits<{ navigate: [] }>()
const { refresh } = useClientConfiguration()
onMounted(() => { void refresh().catch(() => { /* Existing labels remain usable when offline. */ }) })
const route = useRoute()
const { areas, settingsItem, activeItem, activeArea } = useModuleNavigation()
const { countOfArea } = useNavigationCounts()
const { narrow, setNarrow } = useSidebarWidth()
const flyout = useHoverFlyout()
const flyoutOpen = flyout.open

const list = ref<HTMLElement | null>(null)
const panel = ref<HTMLElement | null>(null)
const flyoutTop = ref(0)

/** A line separates start, inbox and the own area from the work areas. */
const firstWork = computed(() => areas.value.findIndex(area => !['start', 'inbox', 'own'].includes(area.id)))
const inSettings = computed(() => route.path === '/settings' || route.path.startsWith('/settings/'))
const flyoutArea = computed(() => areas.value.find(area => area.id === flyoutOpen.value && hasFlyout(area)) ?? null)

function nameOf(area: NavArea) { return area.items.length === 1 ? area.items[0]!.label : area.label }
function isOpen(area: NavArea) { return !narrow.value && area.items.length > 1 && area.id === activeArea.value?.id }
function hasFlyout(area: NavArea) { return area.items.length > 1 && !isOpen(area) }

function onArea(area: NavArea) {
  emit('navigate')
  if (narrow.value && area.items.length > 1) flyout.show(area.id)
  else flyout.close()
}

function toggleWidth() {
  flyout.close()
  setNarrow(!narrow.value)
}

/** Beside its entry, but never below the lower edge. */
watch([flyoutArea, panel], () => {
  const index = areas.value.findIndex(area => area.id === flyoutArea.value?.id)
  const entry = list.value?.querySelectorAll<HTMLElement>('.area')[index]
  if (!entry || !panel.value || !list.value) return
  const box = list.value.parentElement!.getBoundingClientRect()
  const top = entry.getBoundingClientRect().top - box.top - 4
  flyoutTop.value = Math.max(8, Math.min(top, box.height - panel.value.offsetHeight - 8))
}, { flush: 'post' })

/** On low windows the pages of the open area could start below the edge. */
watch(() => activeArea.value?.id, async () => {
  await nextTick()
  list.value?.querySelector('.pages')?.scrollIntoView?.({ block: 'nearest' })
}, { immediate: true, flush: 'post' })

function onOutside(event: PointerEvent) {
  if (event.target instanceof Node && !list.value?.parentElement?.contains(event.target)) flyout.close()
}
onMounted(() => document.addEventListener('pointerdown', onOutside))
onBeforeUnmount(() => document.removeEventListener('pointerdown', onOutside))
</script>

<style scoped>
.module-navigation { position: relative; display: flex; flex-direction: column; height: 100%; }
.areas { flex: 1; min-height: 0; overflow-y: auto; padding: var(--jf-space-1-5); }
.divider { height: 1px; margin: var(--jf-space-1) var(--jf-space-1-5); background: var(--jf-color-border); }
.area { position: relative; display: flex; align-items: center; gap: var(--jf-space-1-5); min-height: var(--jf-touch-target); padding: 0 var(--jf-space-1-5); border-radius: var(--jf-radius-md); color: var(--jf-color-text); font-size: var(--jf-text-sm); font-weight: var(--jf-weight-medium); text-decoration: none; transition: background-color var(--jf-duration); }
.area + .area, .pages + .area { margin-top: 2px; }
.area i { flex: none; width: 18px; text-align: center; color: var(--jf-color-text-muted); }
.area__label { min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.area:hover, .area--peek, .width-toggle:hover { background: var(--surface-hover); }
.area--open { font-weight: var(--jf-weight-bold); }
.area--active { background: var(--jf-color-selected); color: var(--jf-color-selected-text); font-weight: var(--jf-weight-semibold); }
.area--open i, .area--active i { color: var(--jf-color-primary); }
.area:focus-visible, .width-toggle:focus-visible { outline: var(--jf-focus-ring); outline-offset: -2px; }
.pages { margin: 0 0 var(--jf-space-0-5) 20px; padding-left: 9px; border-left: 1px solid var(--jf-color-border); animation: pages-in var(--jf-duration) var(--jf-ease-out); }
.footer { display: flex; flex: none; align-items: center; gap: var(--jf-space-0-5); padding: var(--jf-space-1) var(--jf-space-1-5); border-top: 1px solid var(--jf-color-border); }
.footer .area { flex: 1; min-width: 0; }
.width-toggle { flex: none; width: var(--jf-touch-target); height: var(--jf-touch-target); border: 0; border-radius: var(--jf-radius-md); background: transparent; color: var(--jf-color-text-muted); cursor: pointer; }
.nav-badge { flex: none; margin-left: auto; min-width: 22px; height: 22px; padding: 0 6px; border-radius: 11px; display: inline-flex; align-items: center; justify-content: center; background: var(--jf-color-primary); color: var(--jf-color-on-primary); font-size: var(--jf-text-xs); font-weight: var(--jf-weight-bold); }
.flyout { position: absolute; left: calc(100% - 4px); z-index: 1; width: 220px; padding: var(--jf-space-1); border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-lg); background: var(--jf-color-card); box-shadow: var(--jf-shadow-lg); animation: pages-in var(--jf-duration) var(--jf-ease-out); }
.flyout__title { margin: 0; padding: var(--jf-space-0-5) var(--jf-space-1-5) var(--jf-space-1); font-size: var(--jf-text-sm); font-weight: var(--jf-weight-bold); }
.sr-only { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); white-space: nowrap; }

.module-navigation--narrow .areas { scrollbar-width: none; }
.module-navigation--narrow .area { justify-content: center; padding: 0; }
.module-navigation--narrow .area i { width: auto; font-size: 1.125rem; }
.module-navigation--narrow .area__label { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); }
.module-navigation--narrow .nav-badge { position: absolute; top: 1px; right: 0; min-width: 18px; height: 18px; padding: 0 4px; }
.module-navigation--narrow .divider { margin-inline: 6px; }
.module-navigation--narrow .footer { flex-direction: column; align-items: stretch; }
.module-navigation--narrow .footer .area { flex: none; }

@keyframes pages-in { from { opacity: 0; transform: translateY(-4px); } }
@media (prefers-reduced-motion: reduce) { .pages, .flyout { animation: none; } }
</style>

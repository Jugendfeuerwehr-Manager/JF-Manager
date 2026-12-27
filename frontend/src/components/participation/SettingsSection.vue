<script setup lang="ts">
/**
 * One topic of the participation settings: an open card on a computer, on a phone a row with the
 * current value that unfolds. A section with an error is always open.
 */
import { inject, onMounted, ref, watch } from 'vue'
import { useMobile } from '@/composables/useMobile'
import { OPEN_SECTION } from './settingsSection'
import type { SettingsKey } from './participationSummary'

const props = defineProps<{ id: SettingsKey, title: string, summary?: string, disabled?: boolean, invalid?: boolean, startOpen?: boolean }>()
const { isMobile } = useMobile()
const requested = inject(OPEN_SECTION, null) === props.id
const open = ref(requested || !!props.startOpen || !!props.invalid)
const root = ref<HTMLElement | null>(null)

watch(() => props.invalid, invalid => { if (invalid) open.value = true })
onMounted(() => { if (requested) root.value?.scrollIntoView?.({ block: 'start' }) })
</script>

<template>
  <section ref="root" class="settings-section" :data-section="id">
    <fieldset :disabled="disabled">
      <!-- Buttons inside a legend stay usable in a disabled fieldset, so read-only sections unfold too. -->
      <legend>
        <button v-if="isMobile" type="button" :aria-expanded="open" :aria-controls="`section-${id}`" @click="open = !open">
          <span class="settings-section__head"><strong>{{ title }}</strong><span v-if="summary && !open">{{ summary }}</span></span>
          <i class="pi pi-chevron-down" :class="{ 'settings-section__up': open }" aria-hidden="true"></i>
        </button>
        <template v-else>{{ title }}</template>
      </legend>
      <div v-show="!isMobile || open" :id="`section-${id}`" class="settings-section__body"><slot /></div>
    </fieldset>
  </section>
</template>

<style scoped>
.settings-section { min-width: 0; border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-lg); background: var(--jf-color-card); scroll-margin-top: calc(var(--topbar-height, 64px) + var(--jf-space-2)); }
.settings-section fieldset { min-width: 0; margin: 0; padding: 0; border: 0; }
.settings-section legend { width: 100%; padding: var(--jf-space-2) var(--jf-space-2) 0; font-size: var(--jf-text-lg); font-weight: var(--jf-weight-bold); }
.settings-section__body { display: grid; gap: var(--jf-space-1-5); padding: var(--jf-space-1-5) var(--jf-space-2) var(--jf-space-2); }
.settings-section__body > :deep(p) { margin: 0; }
@media (max-width: 767.98px) {
  .settings-section legend { padding: 0; }
  .settings-section button[aria-expanded] { display: flex; align-items: center; gap: var(--jf-space-1); width: 100%; min-height: 56px; padding: var(--jf-space-1) var(--jf-space-2); border: 0; border-radius: inherit; background: transparent; color: inherit; font: inherit; font-size: var(--jf-text-md); text-align: left; cursor: pointer; }
  .settings-section button[aria-expanded]:focus-visible { outline: var(--jf-focus-ring); outline-offset: -2px; }
  .settings-section__head { flex: 1; display: grid; gap: 2px; min-width: 0; }
  .settings-section__head span { overflow: hidden; color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); font-weight: var(--jf-weight-medium); text-overflow: ellipsis; white-space: nowrap; }
  .settings-section__up { transform: rotate(180deg); }
  .settings-section__body { padding-top: var(--jf-space-0-5); }
}
</style>

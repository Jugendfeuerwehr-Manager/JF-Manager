<template>
  <div class="settings-overview">
    <section v-for="group in settingsStore.navGroups" :key="group.label" class="settings-overview__group">
      <h2 class="settings-overview__label">{{ group.label }}</h2>
      <div class="settings-overview__items">
        <router-link v-for="item in group.items" :key="item.id" :to="`/settings/${item.id}`" class="settings-overview__item">
          <span class="settings-overview__icon" aria-hidden="true"><i :class="item.icon" /></span>
          <span class="settings-overview__text">
            <span class="settings-overview__title">{{ item.title }}</span>
            <span class="settings-overview__description">{{ item.description }}</span>
          </span>
          <i class="pi pi-chevron-right settings-overview__chevron" aria-hidden="true" />
        </router-link>
      </div>
    </section>
  </div>
</template>

<script setup lang="ts">
import { onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { useSettingsStore } from '@/stores/settings'
import { useMobile } from '@/composables/useMobile'

/** Index of the settings on small screens; the page header comes from SettingsLayout. */
const settingsStore = useSettingsStore()
const router = useRouter()
const { isMobile } = useMobile(1024)

onMounted(() => {
  // On desktop the navigation is visible next to the content, so open the first section.
  if (isMobile.value) return
  const firstItem = settingsStore.navGroups[0]?.items[0]
  if (firstItem) router.replace(`/settings/${firstItem.id}`)
})
</script>

<style scoped>
.settings-overview {
  display: flex;
  flex-direction: column;
  gap: var(--jf-space-3);
}

.settings-overview__label {
  margin: 0 0 var(--jf-space-1);
  color: var(--jf-color-text-muted);
  text-transform: uppercase;
  font-size: var(--jf-text-xs);
  letter-spacing: 0.08em;
  font-weight: var(--jf-weight-bold);
}

.settings-overview__items {
  border: 1px solid var(--jf-color-border);
  border-radius: var(--jf-radius-lg);
  background: var(--jf-color-card);
  box-shadow: var(--jf-shadow-sm);
  overflow: hidden;
}

.settings-overview__item {
  display: flex;
  align-items: center;
  gap: var(--jf-space-1-5);
  min-height: var(--jf-touch-target);
  padding: var(--jf-space-1-5) var(--jf-space-2);
  color: var(--jf-color-text);
  text-decoration: none;
  transition: background-color var(--jf-duration);
}

.settings-overview__item + .settings-overview__item {
  border-top: 1px solid var(--jf-color-border);
}

.settings-overview__item:hover {
  background: var(--p-content-hover-background);
}

.settings-overview__item:focus-visible {
  outline: var(--jf-focus-ring);
  outline-offset: -2px;
}

.settings-overview__icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  width: 2.25rem;
  height: 2.25rem;
  border-radius: var(--jf-radius-md);
  background: var(--jf-color-selected);
  color: var(--jf-color-primary);
}

.settings-overview__text {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.settings-overview__title {
  font-weight: var(--jf-weight-semibold);
}

.settings-overview__description {
  font-size: var(--jf-text-sm);
  color: var(--jf-color-text-muted);
}

.settings-overview__chevron {
  flex-shrink: 0;
  font-size: 0.75rem;
  color: var(--jf-color-text-muted);
}
</style>

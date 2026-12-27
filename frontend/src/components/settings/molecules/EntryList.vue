<template>
  <section class="entry-list">
    <h2 v-if="title" class="entry-list__title">{{ title }}</h2>
    <div class="entry-list__card">
      <router-link
        v-for="entry in entries"
        :key="entry.key"
        :to="entry.to"
        class="entry-list__item"
        :class="{ 'entry-list__item--active': entry.key === activeKey }"
        :aria-current="entry.key === activeKey ? 'true' : undefined"
      >
        <InitialsBadge v-if="entry.initialsOf" :name="entry.initialsOf" />
        <span v-else class="entry-list__icon" aria-hidden="true"><i :class="entry.icon" /></span>
        <span class="entry-list__text">
          <strong>{{ entry.title }}</strong>
          <small v-if="entry.subtitle">{{ entry.subtitle }}</small>
        </span>
        <StatusBadge v-if="entry.badge" :label="entry.badge.label" :severity="entry.badge.severity" />
        <i class="pi pi-chevron-right entry-list__chevron" aria-hidden="true" />
      </router-link>
      <p v-if="!entries.length" class="entry-list__empty">{{ emptyText }}</p>
    </div>
  </section>
</template>

<script setup lang="ts">
import InitialsBadge from '@/components/admin/atoms/InitialsBadge.vue'
import StatusBadge, { type StatusSeverity } from '@/components/common/StatusBadge.vue'

export interface ListEntry {
  key: string
  to: string
  title: string
  subtitle?: string
  /** Shows the initials of this name instead of an icon. */
  initialsOf?: string
  icon?: string
  badge?: { label: string; severity: StatusSeverity }
}

withDefaults(defineProps<{ entries: ListEntry[]; activeKey?: string; title?: string; emptyText?: string }>(), {
  activeKey: '',
  title: '',
  emptyText: 'Noch keine Einträge.',
})
</script>

<style scoped>
.entry-list__title { margin: 0 0 var(--jf-space-1); color: var(--jf-color-text-muted); text-transform: uppercase; font-size: var(--jf-text-xs); letter-spacing: 0.08em; font-weight: var(--jf-weight-bold); }
.entry-list__card { border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-lg); background: var(--jf-color-card); box-shadow: var(--jf-shadow-sm); overflow: hidden; }
.entry-list__item { display: flex; align-items: center; gap: var(--jf-space-1-5); min-height: 4rem; padding: var(--jf-space-1) var(--jf-space-2); color: var(--jf-color-text); text-decoration: none; transition: background-color var(--jf-duration); }
.entry-list__item + .entry-list__item { border-top: 1px solid var(--jf-color-border); }
.entry-list__item:hover { background: var(--p-content-hover-background); }
.entry-list__item--active, .entry-list__item--active:hover { background: var(--jf-color-selected); }
.entry-list__item:focus-visible { outline: var(--jf-focus-ring); outline-offset: -2px; }
.entry-list__icon { display: inline-flex; align-items: center; justify-content: center; flex-shrink: 0; width: 2.25rem; height: 2.25rem; border-radius: var(--jf-radius-md); background: var(--jf-color-selected); color: var(--jf-color-primary); }
.entry-list__text { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 2px; overflow-wrap: anywhere; }
.entry-list__text strong { font-weight: var(--jf-weight-semibold); }
.entry-list__text small { color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); }
.entry-list__chevron { flex-shrink: 0; color: var(--jf-color-text-muted); font-size: 0.75rem; }
.entry-list__empty { margin: 0; padding: var(--jf-space-3) var(--jf-space-2); color: var(--jf-color-text-muted); }
</style>

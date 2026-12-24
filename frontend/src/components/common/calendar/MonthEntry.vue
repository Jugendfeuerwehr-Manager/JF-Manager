<template>
  <button
    type="button"
    class="session-pill"
    :class="`session-pill--${tone}`"
    :style="accent ? { '--session-accent': accent } : undefined"
    :title="label"
    :aria-label="label"
  >
    <i :class="[icon, 'session-pill__status']" aria-hidden="true" />
    <span v-if="time" class="session-pill__time">{{ time }}</span>
    <i v-if="restricted" class="pi pi-eye-slash session-pill__recurring" aria-hidden="true" />
    <span class="session-pill__title">{{ title }}</span>
    <i v-if="recurring" class="pi pi-sync session-pill__recurring" aria-hidden="true" />
    <span v-if="news" class="session-pill__news" aria-hidden="true"><i class="pi pi-inbox" />{{ news }}</span>
    <span v-if="detail" class="session-pill__place">{{ detail }}</span>
  </button>
</template>

<script setup lang="ts">
/** One entry in a MonthGrid cell; `label` carries everything that small cells cut off. */
defineProps<{
  title: string
  label: string
  /** Status symbol, e.g. 'pi pi-check' */
  icon: string
  /** draft | published | completed | cancelled | planned | overdue */
  tone: string
  time?: string
  /** Second line, only in large cells */
  detail?: string
  accent?: string
  recurring?: boolean
  /** Only visible to selected people */
  restricted?: boolean
  news?: number
}>()
</script>

<style scoped>
.session-pill {
  --session-accent: var(--jf-color-primary);
  display: flex;
  align-items: center;
  gap: var(--jf-space-0-5);
  width: 100%;
  min-width: 0;
  min-height: 1.5rem;
  padding: 1px var(--jf-space-0-5) 1px calc(var(--jf-space-0-5) + 1px);
  border: 1px solid transparent;
  border-left: 3px solid var(--session-accent);
  border-radius: var(--jf-radius-sm);
  background: color-mix(in srgb, var(--jf-color-primary) 9%, var(--jf-color-card));
  color: var(--jf-color-text);
  font: inherit;
  font-size: var(--jf-text-xs);
  line-height: var(--jf-leading-tight);
  text-align: left;
  cursor: pointer;
  transition: background-color var(--jf-duration);
}

.session-pill:hover {
  background: color-mix(in srgb, var(--jf-color-primary) 17%, var(--jf-color-card));
}

.session-pill__status {
  flex-shrink: 0;
  font-size: 0.7rem;
  color: var(--jf-color-text-muted);
}

.session-pill__time {
  flex-shrink: 0;
  color: var(--jf-color-text-muted);
  font-weight: var(--jf-weight-semibold);
  font-variant-numeric: tabular-nums;
}

.session-pill__title {
  flex: 1;
  min-width: 0;
  overflow: hidden;
  white-space: nowrap;
  text-overflow: ellipsis;
  font-weight: var(--jf-weight-medium);
}

.session-pill__recurring {
  flex-shrink: 0;
  font-size: 0.65rem;
  color: var(--jf-color-text-muted);
}

.session-pill__news {
  display: inline-flex;
  flex-shrink: 0;
  align-items: center;
  gap: 2px;
  padding: 0 4px;
  border-radius: var(--jf-radius-sm);
  background: var(--jf-color-primary);
  color: var(--jf-color-on-primary);
  font-size: 0.65rem;
  font-weight: var(--jf-weight-semibold);
}
.session-pill__news i { font-size: 0.6rem; }
/* Shown only in large cells (UX-09); the full text is always in the label. */
.session-pill__place { display: none; }

/* Status: symbol plus shape, never colour alone */
.session-pill--draft {
  border-style: dashed;
  border-color: var(--jf-color-border);
  border-left: 3px solid var(--session-accent);
  background: var(--jf-color-card);
}

.session-pill--completed .session-pill__status {
  color: var(--p-green-700);
}

.session-pill--cancelled {
  background: var(--jf-color-ground);
  color: var(--jf-color-text-muted);
}

.session-pill--cancelled .session-pill__title {
  text-decoration: line-through;
}

.session-pill--cancelled .session-pill__status {
  color: var(--p-red-700);
}

.app-dark .session-pill--completed .session-pill__status { color: var(--p-green-300); }
.app-dark .session-pill--cancelled .session-pill__status { color: var(--p-red-300); }

/* Planned work without a department colour: neutral, so overdue entries stand out */
.session-pill--planned {
  --session-accent: var(--jf-color-text-muted);
  border-color: var(--jf-color-border);
  border-left-color: var(--session-accent);
  background: var(--jf-color-card);
}

/* Overdue: symbol and border, never colour alone */
.session-pill--overdue {
  --session-accent: var(--jf-color-danger);
  border-color: var(--jf-color-danger);
  background: var(--jf-color-danger-surface);
}
.session-pill--overdue .session-pill__status { color: var(--jf-color-danger); }

.session-pill:focus-visible {
  outline: var(--jf-focus-ring);
  outline-offset: 1px;
}

@media (pointer: coarse) {
  .session-pill { min-height: 2rem; }
}

@container month-calendar (min-width: 75rem) {
  .session-pill { font-size: var(--jf-text-sm); min-height: 1.75rem; }
}

@media (min-width: 1024px) {
  .session-pill { flex: none; max-height: var(--cal-entry-detailed); overflow: hidden; }
  .is-dense .session-pill { max-height: var(--cal-entry-compact); }
}

/* Large screens: titles over two lines */
@container month-calendar (min-width: 100rem) {
  .session-pill {
    flex-wrap: wrap;
    align-items: flex-start;
    row-gap: 2px;
    padding-top: var(--jf-space-0-5);
    padding-bottom: var(--jf-space-0-5);
  }
  .session-pill__status,
  .session-pill__time,
  .session-pill__recurring { line-height: var(--jf-leading-tight); }
  .session-pill__title {
    text-align: left;
    display: -webkit-box;
    -webkit-box-orient: vertical;
    -webkit-line-clamp: 2;
    line-clamp: 2;
    white-space: normal;
    overflow-wrap: anywhere;
  }
  /* Location as a second line under time and title */
  .session-pill__place {
    display: block;
    flex: 1 0 100%;
    min-width: 0;
    padding-left: calc(0.7rem + var(--jf-space-0-5));
    overflow: hidden;
    white-space: nowrap;
    text-overflow: ellipsis;
    color: var(--jf-color-text-muted);
    font-size: var(--jf-text-xs);
  }
  /* Busy days: one line per exercise so more of them fit */
  .is-dense .session-pill { flex-wrap: nowrap; align-items: center; }
  .is-dense .session-pill__title { display: block; white-space: nowrap; text-overflow: ellipsis; }
  .is-dense .session-pill__place { display: none; }
}

/* Narrow containers (small notebooks with sidebar): drop the time first */
@container month-calendar (max-width: 46rem) {
  .session-pill__time,
  .session-pill__recurring { display: none; }
}

/* Phones: chips become thin bars with the title */
@container month-calendar (max-width: 34rem) {
  .session-pill { padding: 0 2px; gap: 2px; font-size: 0.65rem; border-left-width: 2px; }
  .session-pill__status { display: none; }
}
</style>

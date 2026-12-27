<script setup lang="ts">
/** One application. A tap unfolds the positions the person can take, with the reason where not. */
import StatusBadge from '@/components/common/StatusBadge.vue'
import type { BoardApplicant, DraftTarget } from '@/api/participation'

export interface TargetOption { value: DraftTarget, label: string, blocked: string | null }

defineProps<{
  person: BoardApplicant
  wish: string | null
  fit: string
  targets: TargetOption[]
  selected: boolean
  canManage: boolean
  dragging: boolean
}>()
const emit = defineEmits<{ select: [], assign: [target: DraftTarget] }>()
</script>

<template>
  <article class="card" :class="{ 'card--dragging': dragging, 'card--selected': selected }" :draggable="canManage" :aria-label="`${person.name} ${person.lastname}`">
    <component :is="canManage ? 'button' : 'div'" class="card__main" :type="canManage ? 'button' : undefined" :aria-expanded="canManage ? selected : undefined" @click="canManage && emit('select')">
      <span class="card__text">
        <span class="card__top">
          <strong>{{ person.name }} {{ person.lastname }}</strong>
          <StatusBadge v-if="person.state === 'not_selected'" label="nicht berücksichtigt" severity="neutral" icon="pi pi-minus-circle" />
        </span>
        <span v-if="wish" class="card__muted"><i class="pi pi-star" aria-hidden="true"></i> Wunsch: {{ wish }}</span>
        <span class="card__muted">{{ fit }}</span>
        <span class="card__muted">{{ [...person.qualifications, person.recent_assignments ? `${person.recent_assignments}× zugeteilt in 90 Tagen` : 'keine Zuteilung in 90 Tagen'].join(' · ') }}</span>
        <span v-if="person.conflict" class="card__warn"><i class="pi pi-exclamation-triangle" aria-hidden="true"></i> Voraussetzung nicht mehr erfüllt</span>
      </span>
      <i v-if="canManage" class="pi pi-chevron-down card__chevron" :class="{ 'card__chevron--up': selected }" aria-hidden="true"></i>
    </component>
    <ul v-if="canManage && selected" class="card__targets" :aria-label="`${person.name} ${person.lastname} zuteilen`">
      <li v-for="target in targets" :key="String(target.value)">
        <button v-if="!target.blocked" type="button" @click="emit('assign', target.value)"><i class="pi pi-plus" aria-hidden="true"></i>{{ target.label }}</button>
        <span v-else class="card__muted">{{ target.label }}: {{ target.blocked }}</span>
      </li>
    </ul>
  </article>
</template>

<style scoped>
.card { border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-md); background: var(--jf-color-card); overflow: hidden; }
.card[draggable='true'] { cursor: grab; }
.card--dragging { opacity: 0.5; }
.card--selected { border-color: var(--jf-color-primary); box-shadow: inset 0 0 0 1px var(--jf-color-primary); }
.card__main { display: flex; align-items: center; gap: var(--jf-space-1); width: 100%; min-height: 56px; padding: var(--jf-space-1) var(--jf-space-1-5); border: 0; background: transparent; color: inherit; font: inherit; text-align: left; }
button.card__main { cursor: pointer; }
.card__main:focus-visible, .card__targets button:focus-visible { outline: var(--jf-focus-ring); outline-offset: -2px; }
.card__text { flex: 1; display: grid; gap: 2px; min-width: 0; overflow-wrap: anywhere; }
.card__top { display: flex; flex-wrap: wrap; align-items: center; gap: var(--jf-space-1); }
.card__muted { color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); }
.card__warn { color: var(--jf-color-warning); font-size: var(--jf-text-sm); }
.card__chevron { color: var(--jf-color-text-muted); }
.card__chevron--up { transform: rotate(180deg); }
.card__targets { display: grid; gap: var(--jf-space-1); margin: 0; padding: 0 var(--jf-space-1-5) var(--jf-space-1-5); list-style: none; }
.card__targets button { display: flex; align-items: center; gap: var(--jf-space-1); width: 100%; min-height: var(--jf-touch-target); padding: 0 var(--jf-space-1-5); border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-md); background: var(--jf-color-card); color: var(--jf-color-primary); font: inherit; font-weight: var(--jf-weight-semibold); text-align: left; cursor: pointer; }
</style>

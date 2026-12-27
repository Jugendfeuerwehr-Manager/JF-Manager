<script setup lang="ts">
/** "Platz besetzen": who fits this position, wishes first, and why the others do not. */
import { computed } from 'vue'
import AppDialog from '@/components/common/AppDialog.vue'
import type { BoardApplicant, DraftTarget } from '@/api/participation'

export interface Candidate { person: BoardApplicant, blocked: string | null }

const props = defineProps<{ target: DraftTarget | null, label: string, free: number, candidates: Candidate[] }>()
const emit = defineEmits<{ close: [], assign: [memberId: number] }>()

const wishes = (candidate: Candidate) => candidate.person.preferred_slot === props.target
const fitting = computed(() => {
  const list = props.candidates.filter(candidate => !candidate.blocked)
  return [...list.filter(wishes), ...list.filter(candidate => !wishes(candidate))]
})
const others = computed(() => props.candidates.filter(candidate => candidate.blocked))
const recent = (person: BoardApplicant) => (person.recent_assignments ? `${person.recent_assignments}× zugeteilt in 90 Tagen` : 'keine Zuteilung in 90 Tagen')
</script>

<template>
  <AppDialog :visible="target !== null" :header="label" :style="{ width: '36rem' }" @update:visible="emit('close')">
    <div class="picker">
      <p role="status">{{ free === 0 ? 'Alle Plätze sind besetzt.' : free === 1 ? 'Ein Platz ist frei.' : `${free} Plätze sind frei.` }}</p>
      <slot />
      <ul v-if="fitting.length" class="picker__list">
        <li v-for="{ person } in fitting" :key="person.member_id">
          <button type="button" @click="emit('assign', person.member_id)">
            <span class="picker__text">
              <strong>{{ person.name }} {{ person.lastname }}</strong>
              <span v-if="person.preferred_slot === target" class="picker__muted"><i class="pi pi-star" aria-hidden="true"></i> Wunschposition</span>
              <span class="picker__muted">{{ [...person.qualifications, recent(person)].join(' · ') }}</span>
            </span>
            <i class="pi pi-plus" aria-hidden="true"></i>
          </button>
        </li>
      </ul>
      <p v-else-if="free > 0">Keine der offenen Bewerbungen passt zu dieser Position.</p>
      <section v-if="others.length && free > 0" aria-labelledby="picker-others">
        <h3 id="picker-others">Passt nicht</h3>
        <ul class="picker__others">
          <li v-for="{ person, blocked } in others" :key="person.member_id"><span>{{ person.name }} {{ person.lastname }}</span><span>{{ blocked }}</span></li>
        </ul>
      </section>
    </div>
  </AppDialog>
</template>

<style scoped>
.picker { display: grid; gap: var(--jf-space-2); }
.picker p { margin: 0; color: var(--jf-color-text-muted); }
.picker h3 { margin: 0 0 var(--jf-space-1); font-size: var(--jf-text-md); }
.picker ul { margin: 0; padding: 0; list-style: none; }
.picker__list { overflow: hidden; border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-lg); }
.picker__list li + li { border-top: 1px solid var(--jf-color-border); }
.picker__list button { display: flex; align-items: center; gap: var(--jf-space-1); width: 100%; min-height: 60px; padding: var(--jf-space-1) var(--jf-space-2); border: 0; background: transparent; color: var(--jf-color-text); font: inherit; text-align: left; cursor: pointer; }
.picker__list button:hover { background: var(--surface-hover); }
.picker__list button:focus-visible { outline: var(--jf-focus-ring); outline-offset: -2px; }
.picker__list button > i { color: var(--jf-color-primary); }
.picker__text { flex: 1; display: grid; gap: 2px; min-width: 0; }
.picker__muted { color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); }
.picker__others { display: grid; gap: var(--jf-space-1); color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); }
.picker__others li { display: flex; justify-content: space-between; gap: var(--jf-space-2); }
.picker__others li span:last-child { text-align: right; }
</style>

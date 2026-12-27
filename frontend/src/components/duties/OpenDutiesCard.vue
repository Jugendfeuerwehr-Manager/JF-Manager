<template>
  <section v-if="store.openCount" class="open-duties" aria-labelledby="open-duties-title">
    <header>
      <h2 id="open-duties-title"><i class="pi pi-question-circle" aria-hidden="true"></i>{{ openAnswersText(store.openCount) }}</h2>
      <router-link to="/ich/dienste" class="open-duties__all">Meine Dienste<i class="pi pi-arrow-right" aria-hidden="true"></i></router-link>
    </header>
    <ul>
      <li v-for="entry in shown" :key="entry.id">
        <router-link :to="entry.to">
          <span class="open-duties__title">{{ entry.title }}</span>
          <span class="open-duties__when">{{ dutyWhen(entry) }}</span>
          <span v-if="entry.overdue" class="open-duties__until late">Frist abgelaufen</span>
          <span v-else-if="entry.closes_at" class="open-duties__until">bis {{ formatDeadline(entry.closes_at) }} Uhr</span>
        </router-link>
      </li>
    </ul>
    <p v-if="store.openCount > shown.length" class="open-duties__more">und {{ store.openCount - shown.length }} weitere</p>
  </section>
</template>

<script setup lang="ts">
/** Overview: services still waiting for the own answer, as staff or as a linked member. Loaded by the layout. */
import { computed } from 'vue'
import { useDutiesStore } from '@/stores/duties'
import { dutyWhen, openAnswersText } from '@/utils/duties'
import { formatDeadline } from '@/utils/portalSessions'

const SHOWN = 3
const store = useDutiesStore()
const shown = computed(() => [
  ...store.openDuties.map(duty => ({ ...duty, to: `/ich/dienste/${duty.id}` })),
  // Members answer in the list itself; there is no page of their own per service.
  ...store.memberOpen.map(session => ({ ...session, overdue: false, to: '/ich/dienste' })),
].sort((a, b) => `${a.date} ${a.start_time}`.localeCompare(`${b.date} ${b.start_time}`)).slice(0, SHOWN))
</script>

<style scoped>
.open-duties { display: flex; flex-direction: column; gap: var(--jf-space-1); padding: var(--jf-space-2); border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-lg); background: var(--jf-color-card); }
header { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: var(--jf-space-1); }
h2 { display: flex; align-items: center; gap: var(--jf-space-1); margin: 0; font-size: var(--jf-text-md); font-weight: var(--jf-weight-semibold); }
h2 i { color: var(--p-amber-700); }
.app-dark h2 i { color: var(--p-amber-300); }
ul { display: flex; flex-direction: column; gap: var(--jf-space-1); margin: 0; padding: 0; list-style: none; }
a { color: var(--jf-color-primary); font-size: var(--jf-text-sm); font-weight: var(--jf-weight-semibold); text-decoration: none; }
a:focus-visible { outline: var(--jf-focus-ring); outline-offset: 2px; }
.open-duties__all { display: inline-flex; align-items: center; gap: var(--jf-space-0-5); min-height: var(--jf-touch-target); }
li a { display: flex; flex-wrap: wrap; align-items: center; gap: var(--jf-space-0-5) var(--jf-space-1-5); min-height: var(--jf-touch-target); padding: var(--jf-space-1) var(--jf-space-1-5); border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-md); color: var(--jf-color-text); }
.open-duties__when, .open-duties__until { color: var(--jf-color-text-muted); font-weight: var(--jf-weight-medium); }
.open-duties__until { margin-left: auto; }
.open-duties__until.late { color: var(--p-red-700); }
.app-dark .open-duties__until.late { color: var(--p-red-300); }
.open-duties__more { margin: 0; color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); }
</style>

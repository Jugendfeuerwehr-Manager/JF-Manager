<template>
  <section v-if="store.openCount" class="open-duties" aria-labelledby="open-duties-title">
    <header>
      <h2 id="open-duties-title"><i class="pi pi-question-circle" aria-hidden="true"></i>{{ openAnswersText(store.openCount) }}</h2>
      <router-link to="/ich/dienste" class="open-duties__all">Meine Dienste<i class="pi pi-arrow-right" aria-hidden="true"></i></router-link>
    </header>
    <ul>
      <li v-for="duty in shown" :key="duty.id">
        <router-link :to="`/ich/dienste/${duty.id}`">
          <span class="open-duties__title">{{ duty.title }}</span>
          <span class="open-duties__when">{{ dutyWhen(duty) }}</span>
          <span class="open-duties__until" :class="{ late: duty.overdue }">{{ duty.overdue ? 'Frist abgelaufen' : `bis ${formatDeadline(duty.closes_at)} Uhr` }}</span>
        </router-link>
      </li>
    </ul>
  </section>
</template>

<script setup lang="ts">
/** Overview: services still waiting for the own answer. Loaded once by the layout. */
import { computed } from 'vue'
import { useDutiesStore } from '@/stores/duties'
import { dutyWhen, openAnswersText } from '@/utils/duties'
import { formatDeadline } from '@/utils/portalSessions'

const SHOWN = 3
const store = useDutiesStore()
const shown = computed(() => store.duties.filter(duty => duty.state === 'open' && duty.may_answer).slice(0, SHOWN))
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
</style>

<template>
  <section class="duty-list" aria-labelledby="duty-list-title">
    <header class="duty-list__head">
      <h2 id="duty-list-title">{{ title }}</h2>
      <span v-if="store.openDuties.length" class="duty-list__open" role="status"><i class="pi pi-question-circle" aria-hidden="true"></i>{{ openAnswersText(store.openDuties.length) }}</span>
    </header>
    <StateView v-if="store.loading && !store.loaded" kind="loading" title="Dienste werden geladen …" />
    <StateView v-else-if="store.error && !store.loaded" kind="error" :message="store.error" @retry="store.fetchDuties()" />
    <StateView
      v-else-if="!store.duties.length"
      kind="empty"
      title="Keine Dienste"
      message="Hier erscheinen Dienste, für die deine Rückmeldung als Betreuer/in gefragt ist."
    />
    <ul v-else class="duty-list__items">
      <li v-for="duty in store.duties" :key="duty.id">
        <router-link :to="`/ich/dienste/${duty.id}`" class="duty">
          <span class="duty__text">
            <span class="duty__when">{{ dutyWhen(duty) }}</span>
            <span class="duty__title">{{ duty.title }}</span>
            <span v-if="duty.place" class="duty__place">{{ duty.place }}</span>
          </span>
          <span class="duty__badges">
            <RestrictedBadge v-if="duty.restricted" />
            <StatusBadge v-if="duty.session_status === 'cancelled'" label="Dienst abgesagt" severity="danger" icon="pi pi-ban" />
            <StatusBadge v-else v-bind="dutyStateMeta(duty.state)" />
          </span>
          <i class="pi pi-chevron-right duty__go" aria-hidden="true"></i>
        </router-link>
      </li>
    </ul>
  </section>
</template>

<script setup lang="ts">
import { onMounted } from 'vue'
import RestrictedBadge from '@/components/common/RestrictedBadge.vue'
import StateView from '@/components/common/StateView.vue'
import StatusBadge from '@/components/common/StatusBadge.vue'
import { useDutiesStore } from '@/stores/duties'
import { dutyStateMeta, dutyWhen, openAnswersText } from '@/utils/duties'

withDefaults(defineProps<{ title?: string }>(), { title: 'Als Betreuer/in' })
const store = useDutiesStore()
onMounted(() => { void store.fetchDuties() })
</script>

<style scoped>
.duty-list { display: flex; flex-direction: column; gap: var(--jf-space-1); }
.duty-list__head { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: var(--jf-space-1); }
h2 { margin: 0; font-size: var(--jf-text-md); font-weight: var(--jf-weight-semibold); }
.duty-list__open { display: inline-flex; align-items: center; gap: var(--jf-space-0-5); font-size: var(--jf-text-sm); font-weight: var(--jf-weight-semibold); }
.duty-list__items { display: flex; flex-direction: column; gap: var(--jf-space-1); margin: 0; padding: 0; list-style: none; }
.duty { display: flex; align-items: center; gap: var(--jf-space-1-5); min-height: var(--jf-touch-target); padding: var(--jf-space-1-5) var(--jf-space-2); border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-lg); background: var(--jf-color-card); color: var(--jf-color-text); text-decoration: none; }
.duty:hover { border-color: var(--jf-color-primary); }
.duty:focus-visible { outline: var(--jf-focus-ring); outline-offset: 2px; }
.duty__text { flex: 1 1 auto; min-width: 0; display: flex; flex-direction: column; gap: 2px; }
.duty__when, .duty__place { color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); }
.duty__title { font-weight: var(--jf-weight-semibold); overflow-wrap: anywhere; }
.duty__badges { display: flex; flex-wrap: wrap; justify-content: flex-end; gap: var(--jf-space-0-5); }
.duty__go { color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); }
@media (max-width: 480px) { .duty { flex-wrap: wrap; } .duty__text { flex-basis: calc(100% - 2.5rem); } .duty__go { order: 1; } .duty__badges { order: 2; flex-basis: 100%; justify-content: flex-start; } }
</style>

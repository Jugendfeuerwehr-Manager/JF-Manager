<template>
  <section v-if="running.length || tiles.length" class="fire-today" aria-labelledby="fire-today-title">
    <h2 id="fire-today-title">Feuerwehr heute</h2>
    <router-link v-for="op in running" :key="op.id" :to="op.checked_in || mayOperations ? { name: 'operations', query: { id: String(op.id) } } : { name: 'operation-check-in' }" class="fire-today__running">
      <span class="fire-today__dot" aria-hidden="true"></span>
      <span class="fire-today__running-text">
        <strong>{{ op.keyword || 'Einsatz' }} läuft</strong>
        <span>seit {{ formatTime(op.alarm_at) }}<template v-if="op.place"> · {{ op.place }}</template> · {{ op.checked_in ? 'du bist eingebucht' : 'du bist noch nicht eingebucht' }}</span>
      </span>
      <span class="fire-today__cta">{{ op.checked_in ? 'Öffnen' : 'Einbuchen' }}<i class="pi pi-arrow-right" aria-hidden="true"></i></span>
    </router-link>
    <div v-if="tiles.length" class="fire-today__tiles">
      <router-link v-for="tile in tiles" :key="tile.key" :to="tile.to" class="fire-today__tile">
        <span class="fire-today__module">{{ tile.module }}</span>
        <span class="fire-today__value"><strong :class="`is-${tile.tone}`">{{ tile.value }}</strong> {{ tile.label }}</span>
        <span v-if="tile.hint" class="fire-today__hint">{{ tile.hint }}</span>
        <span class="fire-today__cta">{{ tile.link }}<i class="pi pi-arrow-right" aria-hidden="true"></i></span>
      </router-link>
    </div>
  </section>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import type { RouteLocationRaw } from 'vue-router'
import { awardsApi } from '@/api/awards'
import { equipmentApi } from '@/api/equipment'
import { formatTime, operationsApi, type OpenOperation } from '@/api/operations'
import { moduleEnabled } from '@/composables/useClientConfiguration'
import { useAuthStore } from '@/stores/auth'
import { formatDay } from '@/utils/equipmentDue'

/**
 * One tile per switched-on fire-brigade module, only with what is to do now; each leads into the matching tab.
 * A tile whose source fails or has nothing to do simply stays away – the dashboard has its own error notice.
 */
interface Tile { key: string; module: string; value: number; label: string; hint?: string; link: string; to: RouteLocationRaw; tone: 'warning' | 'danger' | 'neutral' }

const auth = useAuthStore()
const mayOperations = computed(() => auth.hasPerm('operations.view_operation'))
const running = ref<OpenOperation[]>([])
const found = ref<Record<string, Tile>>({})
const order = ['equipment', 'briefings', 'awards']
const tiles = computed(() => order.map((key) => found.value[key]).filter((tile): tile is Tile => Boolean(tile)))

async function loadOperations() {
  if (!moduleEnabled('operations')) return
  running.value = (await operationsApi.openForMe()).data
}

async function loadEquipment() {
  if (!moduleEnabled('equipment') || !auth.hasPerm('equipment.view_assetinspection')) return
  const data = (await equipmentApi.overview()).data
  if (!data.can_see_dues) return
  const count = (key: string) => data.todos.find((todo) => todo.key === key)?.count ?? 0
  const overdue = count('overdue'), soon = count('7'), broken = count('broken')
  if (!overdue && !soon && !broken) return
  found.value.equipment = {
    key: 'equipment', module: 'Geräte & PSA', value: overdue + soon, label: 'Prüfungen fällig', tone: overdue ? 'danger' : 'warning',
    hint: [overdue ? `${overdue} überfällig` : '', soon ? `${soon} in den nächsten 7 Tagen` : '', broken ? `${broken} defekt` : ''].filter(Boolean).join(' · '),
    link: 'Prüffristen', to: { name: 'equipment-due' },
  }
}

async function loadBriefings() {
  if (!moduleEnabled('briefings') || !auth.hasPerm('operations.view_briefing')) return
  const due = (await operationsApi.dueBriefings()).data
  if (!due.length) return
  found.value.briefings = {
    key: 'briefings', module: 'Einweisungen', value: due.length, label: due.length === 1 ? 'Wiederholung fällig' : 'Wiederholungen fällig',
    tone: due.some((d) => d.overdue) ? 'danger' : 'warning',
    hint: due.slice(0, 2).map((d) => `${d.title} am ${formatDay(d.repeat_on)}`).join(' · '),
    link: 'Einweisungen', to: { name: 'briefings' },
  }
}

async function loadAwards() {
  if (!moduleEnabled('awards') || !auth.hasPerm('members.view_event')) return
  const year = new Date().getFullYear()
  const due = (await awardsApi.proposals(year)).data.results.filter((p) => p.status === 'due')
  if (!due.length) return
  const honours = due.filter((p) => p.rule.kind === 'honour').length
  found.value.awards = {
    key: 'awards', module: 'Ehrungen & Beförderungen', value: due.length, label: `fällig in ${year}`, tone: 'neutral',
    hint: [honours ? `${honours} ${honours === 1 ? 'Ehrung' : 'Ehrungen'}` : '', due.length - honours ? `${due.length - honours} ${due.length - honours === 1 ? 'Beförderung' : 'Beförderungen'}` : ''].filter(Boolean).join(', '),
    link: 'Ehrungen', to: { name: 'awards' },
  }
}

onMounted(() => {
  for (const load of [loadOperations, loadEquipment, loadBriefings, loadAwards]) void load().catch(() => { /* tile stays away */ })
})
</script>

<style scoped>
.fire-today { display: grid; gap: var(--jf-space-1-5); margin-bottom: var(--jf-space-3); }
.fire-today h2 { margin: 0; font-size: var(--jf-text-lg); }
.fire-today__running { display: flex; flex-wrap: wrap; align-items: center; gap: var(--jf-space-1-5); padding: var(--jf-space-1-5) var(--jf-space-2); border: 2px solid var(--jf-color-danger); border-radius: var(--jf-radius-lg); background: var(--jf-color-card); color: var(--jf-color-text); text-decoration: none; }
.fire-today__dot { width: 10px; height: 10px; border-radius: 50%; background: var(--jf-color-danger); }
.fire-today__running-text { flex: 1 1 16rem; display: grid; gap: 2px; font-size: var(--jf-text-sm); }
.fire-today__running-text strong { font-size: var(--jf-text-md); }
.fire-today__tiles { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(15rem, 100%), 1fr)); gap: var(--jf-space-1-5); }
.fire-today__tile { display: grid; gap: var(--jf-space-0-5); align-content: start; padding: var(--jf-space-2); border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-lg); background: var(--jf-color-card); color: var(--jf-color-text); text-decoration: none; }
.fire-today__tile:hover, .fire-today__running:hover { background: var(--surface-hover); }
.fire-today__tile:focus-visible, .fire-today__running:focus-visible { outline: var(--jf-focus-ring); outline-offset: 2px; }
.fire-today__module { color: var(--jf-color-text-muted); font-size: var(--jf-text-xs); font-weight: var(--jf-weight-bold); letter-spacing: 0.06em; text-transform: uppercase; }
.fire-today__value { font-size: var(--jf-text-sm); }
.fire-today__value strong { font-size: var(--jf-text-2xl); margin-right: var(--jf-space-0-5); }
.fire-today__value .is-danger { color: var(--jf-color-danger); }
.fire-today__value .is-warning { color: var(--jf-color-warning); }
.fire-today__hint { color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); }
.fire-today__cta { display: inline-flex; align-items: center; gap: var(--jf-space-0-5); color: var(--jf-color-primary); font-size: var(--jf-text-sm); font-weight: var(--jf-weight-semibold); }
</style>

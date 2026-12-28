<template>
  <section v-if="store.running.length || store.tiles.length || store.afterUse" class="fire-today" aria-labelledby="fire-today-title">
    <h2 id="fire-today-title">Feuerwehr heute</h2>
    <router-link v-for="op in store.running" :key="op.id" :to="{ name: 'operation-detail', params: { id: String(op.id) } }" class="fire-today__running">
      <span class="fire-today__dot" aria-hidden="true"></span>
      <span class="fire-today__running-text">
        <strong>{{ op.keyword || op.kind || 'Einsatz' }} läuft</strong>
        <span>{{ [`seit ${formatTime(op.alarm_at)}`, op.street, op.city].filter(Boolean).join(' · ') }}</span>
      </span>
      <span class="fire-today__cta">Öffnen<i class="pi pi-arrow-right" aria-hidden="true"></i></span>
    </router-link>
    <router-link v-if="store.afterUse" :to="store.afterUseLink" class="fire-today__running">
      <i class="pi pi-check-square" aria-hidden="true"></i>
      <span class="fire-today__running-text">
        <strong>{{ store.afterUse === 1 ? '1 Gerät' : `${store.afterUse} Geräte` }} nach dem Einsatz prüfen</strong>
        <span>Benutzte Geräte aus abgeschlossenen Einsätzen</span>
      </span>
      <span class="fire-today__cta">Prüfliste öffnen<i class="pi pi-arrow-right" aria-hidden="true"></i></span>
    </router-link>
    <div v-if="store.tiles.length" class="fire-today__tiles">
      <router-link v-for="tile in store.tiles" :key="tile.key" :to="tile.to" class="fire-today__tile">
        <span class="fire-today__module">{{ tile.module }}</span>
        <span class="fire-today__value"><strong :class="`is-${tile.tone}`">{{ tile.value }}</strong> {{ tile.label }}</span>
        <span v-if="tile.hint" class="fire-today__hint">{{ tile.hint }}</span>
        <span class="fire-today__cta">{{ tile.link }}<i class="pi pi-arrow-right" aria-hidden="true"></i></span>
      </router-link>
    </div>
    <section v-if="store.dates.length" class="fire-today__dates" aria-labelledby="fire-dates-title">
      <h3 id="fire-dates-title">Termine der nächsten zwei Wochen</h3>
      <ul>
        <li v-for="entry in store.dates" :key="entry.key">
          <router-link :to="entry.to"><strong>{{ dayLabel(entry.at) }}</strong><span>{{ entry.title }}<span class="fire-today__hint">{{ entry.kind }}</span></span></router-link>
        </li>
      </ul>
    </section>
  </section>
</template>

<script setup lang="ts">
import { onMounted } from 'vue'
import { formatTime } from '@/api/operations'
import { useFireTodayStore } from '@/stores/fireToday'

/** What is to do now in the switched-on fire-brigade modules, plus the dates of the next two weeks. */
const store = useFireTodayStore()

function dayLabel(at: string) {
  const timed = at.length > 10
  const date = new Date(timed ? at : `${at}T00:00:00`)
  const day = date.toLocaleDateString('de-DE', { weekday: 'short', day: '2-digit', month: '2-digit' })
  return timed ? `${day} ${date.toLocaleTimeString('de-DE', { hour: '2-digit', minute: '2-digit' })}` : day
}
onMounted(store.load)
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
.fire-today__dates { padding: var(--jf-space-2); border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-lg); background: var(--jf-color-card); }
.fire-today__dates h3 { margin: 0 0 var(--jf-space-1); font-size: var(--jf-text-md); }
.fire-today__dates ul { list-style: none; margin: 0; padding: 0; display: grid; grid-template-columns: repeat(auto-fit, minmax(min(22rem, 100%), 1fr)); column-gap: var(--jf-space-3); }
.fire-today__dates a { display: grid; grid-template-columns: 8.5rem 1fr; gap: var(--jf-space-1); align-items: center; min-height: 3rem; padding: var(--jf-space-0-5) 0; border-top: 1px solid var(--jf-color-border); color: var(--jf-color-text); font-size: var(--jf-text-sm); text-decoration: none; }
.fire-today__dates a:hover { background: var(--surface-hover); }
.fire-today__dates a:focus-visible { outline: var(--jf-focus-ring); outline-offset: 2px; }
.fire-today__dates .fire-today__hint { display: block; }
.fire-today__module { color: var(--jf-color-text-muted); font-size: var(--jf-text-xs); font-weight: var(--jf-weight-bold); letter-spacing: 0.06em; text-transform: uppercase; }
.fire-today__value { font-size: var(--jf-text-sm); }
.fire-today__value strong { font-size: var(--jf-text-2xl); margin-right: var(--jf-space-0-5); }
.fire-today__value .is-danger { color: var(--jf-color-danger); }
.fire-today__value .is-warning { color: var(--jf-color-warning); }
.fire-today__hint { color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); }
.fire-today__cta { display: inline-flex; align-items: center; gap: var(--jf-space-0-5); color: var(--jf-color-primary); font-size: var(--jf-text-sm); font-weight: var(--jf-weight-semibold); }
</style>

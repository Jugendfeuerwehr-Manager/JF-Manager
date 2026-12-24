<template>
  <section aria-labelledby="step-gear">
    <h2 id="step-gear">Welche Geräte wurden benutzt?</h2>
    <p class="lead">Beladung {{ vehicleName }}. Angetippte Stücke landen auf der Prüfliste des Gerätewarts.</p>
    <p v-if="!groups.length" class="lead">Für dieses Fahrzeug ist noch keine Beladung erfasst.</p>
    <div v-for="group in groups" :key="group.name" class="group">
      <h3>{{ group.name }}</h3>
      <div class="chips">
        <button
          v-for="item in group.items" :key="item.id" type="button" class="tile gear" :class="{ 'is-on': used.includes(item.id) }"
          :aria-pressed="used.includes(item.id)" :disabled="disabled" @click="toggle(item.id)"
        ><i v-if="used.includes(item.id)" class="pi pi-check" aria-hidden="true"></i><strong>{{ item.name }}</strong><span class="muted">{{ missing.includes(item.id) ? 'fehlt' : item.number }}</span></button>
      </div>
    </div>
    <div class="group">
      <h3>Ist etwas defekt oder fehlt?</h3>
      <article v-for="(problem, index) in problems" :key="index" class="tile problem">
        <template v-if="problem.done">
          <p><i class="pi pi-check" aria-hidden="true"></i> Schon gemeldet: {{ describe(problem) }}</p>
        </template>
        <template v-else>
          <label>{{ problem.missing ? 'Was fehlt?' : 'Was ist defekt?' }}
            <select class="tile" :value="problem.asset ?? ''" :disabled="disabled" @change="set(index, { asset: Number(($event.target as HTMLSelectElement).value) || null })">
              <option value="">{{ problem.missing ? 'Bitte wählen' : 'Das Fahrzeug selbst' }}</option>
              <option v-for="item in items" :key="item.id" :value="item.id">{{ [item.name, item.number].filter(Boolean).join(' · ') }}</option>
            </select>
          </label>
          <label>{{ problem.missing ? 'Zuletzt gesehen' : 'Was ist kaputt?' }}
            <input class="tile" type="text" maxlength="120" :value="problem.text" :disabled="disabled" @change="set(index, { text: ($event.target as HTMLInputElement).value })" />
          </label>
          <button type="button" class="tile action" :disabled="disabled" @click="emit('problems', problems.filter((_, i) => i !== index))">Entfernen</button>
        </template>
      </article>
      <div class="chips">
        <button type="button" class="tile gear" :disabled="disabled" @click="add(false)"><strong>Mangel melden</strong></button>
        <button v-if="items.length" type="button" class="tile gear" :disabled="disabled" @click="add(true)"><strong>Etwas fehlt</strong></button>
      </div>
      <p class="lead">Mängel gehen mit dem Absenden an die Werkstatt.</p>
    </div>
  </section>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import type { AssetRef, LoadItem, ReportProblem } from '@/types/operations'

interface Props { vehicleName: string; load: LoadItem[]; extra: AssetRef[]; used: number[]; problems: ReportProblem[]; missing: number[]; disabled?: boolean }
const props = defineProps<Props>()
const emit = defineEmits<{ used: [assets: number[]]; problems: [problems: ReportProblem[]] }>()

const items = computed(() => [...props.load, ...props.extra.filter((asset) => !props.load.some((item) => item.id === asset.id))])
const groups = computed(() => {
  const byCompartment = new Map<string, AssetRef[]>()
  // Breathing apparatus has its own step
  for (const item of props.load.filter((asset) => !asset.respiratory)) {
    const name = item.compartment || 'Ohne Fach'
    byCompartment.set(name, [...(byCompartment.get(name) ?? []), item])
  }
  const rows = [...byCompartment].sort(([a], [b]) => a.localeCompare(b, 'de', { numeric: true })).map(([name, list]) => ({ name, items: list }))
  return props.extra.length ? [...rows, { name: 'Nicht vom Fahrzeug', items: props.extra }] : rows
})

function toggle(id: number) {
  emit('used', props.used.includes(id) ? props.used.filter((asset) => asset !== id) : [...props.used, id])
}
function add(missing: boolean) {
  emit('problems', [...props.problems, { asset: null, missing, text: '' }])
}
function set(index: number, patch: Partial<ReportProblem>) {
  emit('problems', props.problems.map((problem, i) => (i === index ? { ...problem, ...patch } : problem)))
}
function describe(problem: ReportProblem) {
  const name = items.value.find((item) => item.id === problem.asset)?.name ?? props.vehicleName
  return [name, problem.missing ? 'fehlt' : '', problem.text].filter(Boolean).join(', ')
}
</script>

<style scoped src="./vehicleReport.css"></style>
<style scoped>
.group { display: grid; gap: 0.625rem; }
.chips { display: flex; flex-wrap: wrap; gap: 0.625rem; }
.gear { display: inline-flex; align-items: center; gap: var(--jf-space-1); min-height: 4rem; padding: 0 1.25rem; font-size: var(--jf-text-md); text-align: left; }
.problem { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(14rem, 100%), 1fr)); gap: var(--jf-space-1-5); align-items: end; padding: var(--jf-space-2); }
.problem p { margin: 0; }
.problem label { display: grid; gap: var(--jf-space-0-5); font-weight: var(--jf-weight-semibold); }
.problem input, .problem select, .action { width: 100%; min-height: 3.5rem; padding: 0 var(--jf-space-1-5); font-size: var(--jf-text-md); }
</style>

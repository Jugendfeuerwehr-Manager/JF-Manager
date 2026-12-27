<template>
  <section aria-labelledby="step-as">
    <h2 id="step-as">Atemschutz</h2>
    <p class="lead">Wer war unter Atemschutz? Tippe die Namen an und trage Geräte, Drücke und Zeit ein.</p>
    <p v-if="!crew.length" class="lead">Trage zuerst die Besatzung ein.</p>
    <div class="who">
      <button
        v-for="person in people" :key="person.member" type="button" class="tile name" :class="{ 'is-on': person.on }" :aria-pressed="person.on"
        :disabled="disabled || person.confirmed" @click="toggle(person.member)"
      ><i v-if="person.on" class="pi pi-check" aria-hidden="true"></i><span><strong>{{ person.name }}</strong><br><span class="muted">{{ person.seat }}</span><template v-if="person.check"><br><span class="check"><i class="pi pi-exclamation-triangle" aria-hidden="true"></i> Atemschutz prüfen</span></template></span></button>
    </div>
    <p v-if="people.some((person) => person.check)" class="lead">„Atemschutz prüfen“ heißt: Es liegt nicht alles vor, was für Atemschutz nötig ist. Eintragen geht trotzdem.</p>
    <article v-for="(entry, index) in entries" :key="`${entry.member}-${index}`" class="tile card">
      <header>
        <h3>{{ names.get(entry.member) }}<span v-if="roundOf(index) > 1" class="muted"> · {{ roundOf(index) }}. Einsatz</span></h3>
        <span v-if="isConfirmed(index)" class="muted"><i class="pi pi-lock" aria-hidden="true"></i> von der Einsatzleitung bestätigt</span>
        <button v-else-if="roundOf(index) > 1" type="button" class="tile small" :disabled="disabled" @click="remove(index)">Entfernen</button>
      </header>
      <div class="devices">
        <label>Atemschutzgerät
          <select class="tile" :value="entry.breathing_apparatus ?? ''" :disabled="disabled || isConfirmed(index)" @change="setAsset(index, 'breathing_apparatus', $event)">
            <option value="">nicht angegeben</option>
            <option v-for="asset in choices" :key="asset.id" :value="asset.id">{{ assetLabel(asset) }}</option>
          </select>
        </label>
        <label>Maske
          <select class="tile" :value="entry.mask ?? ''" :disabled="disabled || isConfirmed(index)" @change="setAsset(index, 'mask', $event)">
            <option value="">nicht angegeben</option>
            <option v-for="asset in choices" :key="asset.id" :value="asset.id">{{ assetLabel(asset) }}</option>
          </select>
        </label>
      </div>
      <div class="values">
        <StepperField label="Druck vorher" unit="bar" :step="10" :start="300" :max="400" large :model-value="entry.pressure_start" :disabled="disabled || isConfirmed(index)" @update:model-value="set(index, { pressure_start: $event })" />
        <StepperField label="Druck nachher" unit="bar" :step="10" :start="100" :max="400" large :model-value="entry.pressure_end" :disabled="disabled || isConfirmed(index)" @update:model-value="set(index, { pressure_end: $event })" />
        <StepperField label="Dauer" unit="Minuten" :start="20" :max="600" large :model-value="entry.respiratory_minutes" :disabled="disabled || isConfirmed(index)" @update:model-value="set(index, { respiratory_minutes: $event })" />
      </div>
      <p v-if="pressureWrong(entry)" class="warn" role="alert"><i class="pi pi-exclamation-triangle" aria-hidden="true"></i> Der Druck nachher liegt über dem Druck vorher.</p>
      <button v-if="isLast(index)" type="button" class="tile small" :disabled="disabled" @click="again(entry.member)">Ging noch einmal vor</button>
    </article>
    <p class="lead">Als Nachweis zählt ein Eintrag, sobald die Einsatzleitung ihn bestätigt hat.</p>
  </section>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import StepperField from '@/components/operations/atoms/StepperField.vue'
import type { AssetRef, CrewCandidate, CrewEntry, LoadItem, OperationPerson, RespiratoryEntry, Seat } from '@/types/operations'

interface Props {
  entries: RespiratoryEntry[]
  crew: CrewEntry[]
  seats: Seat[]
  candidates?: CrewCandidate[]
  names: Map<number, string>
  people: OperationPerson[]
  load: LoadItem[]
  assets: AssetRef[]
  disabled?: boolean
}
const props = withDefaults(defineProps<Props>(), { candidates: () => [] })
const emit = defineEmits<{ change: [entries: RespiratoryEntry[]] }>()

const EMPTY = { breathing_apparatus: null, mask: null, pressure_start: null, pressure_end: null, respiratory_minutes: null }
/** Confirmed uses per person; the server keeps the entries of a person in order. */
const confirmedCount = computed(() => {
  const counts = new Map<number, number>()
  for (const person of props.people) if (person.confirmed_at && person.member !== null) counts.set(person.member, (counts.get(person.member) ?? 0) + 1)
  return counts
})
// Seats with a breathing apparatus first
const hasApparatus = (key: string) => Number(props.seats.find((seat) => seat.key === key)?.respiratory ?? false)
const people = computed(() =>
  [...props.crew]
    .sort((a, b) => hasApparatus(b.seat) - hasApparatus(a.seat))
    .map((entry) => ({
      member: entry.member,
      name: props.names.get(entry.member) ?? '',
      seat: props.seats.find((seat) => seat.key === entry.seat)?.label ?? '',
      on: props.entries.some((use) => use.member === entry.member),
      confirmed: confirmedCount.value.has(entry.member),
      check: props.candidates.find((candidate) => candidate.id === entry.member)?.respiratory_ready === false,
    })),
)
/** Devices on this vehicle first. */
const choices = computed(() => {
  const own = props.load.filter((asset) => asset.respiratory)
  const ids = new Set(own.map((asset) => asset.id))
  return [...own, ...props.assets.filter((asset) => !ids.has(asset.id))]
})
const assetLabel = (asset: AssetRef) => [asset.name, asset.number].filter(Boolean).join(' · ')
const roundOf = (index: number) => props.entries.slice(0, index + 1).filter((entry) => entry.member === props.entries[index]?.member).length
const isLast = (index: number) => !props.entries.slice(index + 1).some((entry) => entry.member === props.entries[index]?.member)
const isConfirmed = (index: number) => roundOf(index) <= (confirmedCount.value.get(props.entries[index]?.member ?? 0) ?? 0)
const pressureWrong = (entry: RespiratoryEntry) =>
  entry.pressure_start !== null && entry.pressure_end !== null && entry.pressure_end > entry.pressure_start

function toggle(member: number) {
  const without = props.entries.filter((entry) => entry.member !== member)
  emit('change', without.length < props.entries.length ? without : [...props.entries, { member, ...EMPTY }])
}
function set(index: number, patch: Partial<RespiratoryEntry>) {
  emit('change', props.entries.map((entry, i) => (i === index ? { ...entry, ...patch } : entry)))
}
function setAsset(index: number, field: 'breathing_apparatus' | 'mask', event: Event) {
  set(index, { [field]: Number((event.target as HTMLSelectElement).value) || null })
}
function again(member: number) {
  const mask = props.entries.find((entry) => entry.member === member)?.mask ?? null
  emit('change', [...props.entries, { member, ...EMPTY, mask }])
}
function remove(index: number) {
  emit('change', props.entries.filter((_, i) => i !== index))
}
</script>

<style scoped src="./vehicleReport.css"></style>
<style scoped>
.who { display: flex; flex-wrap: wrap; gap: 0.625rem; }
.name { display: flex; align-items: center; gap: var(--jf-space-1); min-height: 4rem; padding: var(--jf-space-0-5) var(--jf-space-2); font-size: var(--jf-text-md); text-align: left; }
.card { display: grid; gap: var(--jf-space-1-5); padding: var(--jf-space-2); }
.card header { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: var(--jf-space-1); }
.devices { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(15rem, 100%), 1fr)); gap: var(--jf-space-1-5); }
.devices label { display: grid; gap: var(--jf-space-0-5); font-weight: var(--jf-weight-semibold); }
select { width: 100%; min-height: 3.5rem; padding: 0 var(--jf-space-1-5); font-size: var(--jf-text-md); }
.values { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(13rem, 100%), 1fr)); gap: var(--jf-space-1-5); }
.small { justify-self: start; min-height: 3rem; padding: 0 var(--jf-space-2); font-size: var(--jf-text-md); font-weight: var(--jf-weight-semibold); }
.check { color: var(--jf-color-warning); font-size: var(--jf-text-sm); font-weight: var(--jf-weight-semibold); }
.warn { margin: 0; color: var(--jf-color-danger); font-weight: var(--jf-weight-semibold); }
</style>

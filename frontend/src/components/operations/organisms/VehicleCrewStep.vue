<template>
  <section aria-labelledby="step-crew">
    <h2 id="step-crew">Wer sitzt wo?</h2>
    <p class="lead">Tippe auf einen Platz und dann auf den Namen. {{ filled }} von {{ seats.length }} Plätzen sind besetzt.</p>
    <div class="crew">
      <div class="seats">
        <button
          v-for="seat in seats" :key="seat.key" type="button" class="tile seat" :class="{ 'is-on': seat.key === active }"
          :aria-pressed="seat.key === active" :disabled="disabled" @click="active = seat.key"
        >
          <span class="muted">{{ seat.label }}</span>
          <strong>{{ nameAt(seat.key) || 'Frei' }}</strong>
          <span v-if="departmentAt(seat.key)" class="muted">{{ departmentAt(seat.key) }}</span>
          <span v-if="seat.key === DRIVER && driverUnproven" class="warn"><i class="pi pi-exclamation-triangle" aria-hidden="true"></i> Führerschein prüfen</span>
        </button>
      </div>
      <div class="tile picker">
        <h3>{{ activeLabel }} {{ nameAt(active) ? 'ändern' : 'besetzen' }}</h3>
        <p v-if="active === DRIVER && driverUnproven" class="warn" role="status"><i class="pi pi-exclamation-triangle" aria-hidden="true"></i> Für {{ nameAt(DRIVER) }} liegt kein gültiger Nachweis der Klasse {{ licence }} vor. Der Platz bleibt trotzdem besetzt.</p>
        <button v-if="nameAt(active)" type="button" class="tile person" :disabled="disabled" @click="free"><strong>Platz frei machen</strong></button>
        <button v-if="otherDepartments" type="button" class="tile person person--center" :class="{ 'is-on': all }" :aria-pressed="all" @click="toggleAll">
          <strong>{{ all ? 'Nur die eigene Abteilung' : 'Andere Abteilungen zeigen' }}</strong>
        </button>
        <label class="sr-only" for="crew-search">Name suchen</label>
        <input id="crew-search" v-model="search" type="search" class="tile search" placeholder="Name suchen" autocomplete="off" />
        <ul>
          <li v-for="person in available" :key="person.id">
            <button type="button" class="tile person" :disabled="disabled" @click="seat(person)">
              <strong>{{ person.name }}</strong>
              <span v-if="person.on_vehicle" class="muted">auf {{ person.on_vehicle }}</span>
              <span v-else-if="mixed" class="muted">{{ person.department }}</span>
              <span v-if="active === DRIVER && person.may_drive === false" class="warn">ohne Nachweis Klasse {{ licence }}</span>
            </button>
          </li>
        </ul>
        <p v-if="!available.length" class="muted">{{ search ? 'Niemand mit diesem Namen.' : 'Alle sind eingeteilt.' }}</p>
      </div>
    </div>
  </section>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import { useConfirm } from 'primevue/useconfirm'
import type { CrewCandidate, CrewEntry } from '@/types/operations'

interface Props {
  seats: { key: string; label: string }[]
  crew: CrewEntry[]
  candidates: CrewCandidate[]
  names: Map<number, string>
  otherDepartments: boolean
  vehicleName: string
  licence?: string
  disabled?: boolean
}
const props = withDefaults(defineProps<Props>(), { licence: '' })
const emit = defineEmits<{ change: [crew: CrewEntry[]]; 'show-all': [all: boolean] }>()
const confirm = useConfirm()

const entryAt = (seat: string) => props.crew.find((entry) => entry.seat === seat)
const active = ref(props.seats.find((seat) => !entryAt(seat.key))?.key ?? props.seats[0]?.key ?? '')
const all = ref(false)
const search = ref('')
const DRIVER = 'driver'
/** Only a clear "no" warns: without a class at the vehicle or evidence in use the server answers null. */
const driverUnproven = computed(() => props.candidates.find((person) => person.id === entryAt(DRIVER)?.member)?.may_drive === false)
// The department only helps to tell people apart when several are listed.
const mixed = computed(() => new Set(props.candidates.map((person) => person.department)).size > 1)
const filled = computed(() => props.crew.length)
const activeLabel = computed(() => props.seats.find((seat) => seat.key === active.value)?.label ?? '')
const available = computed(() => {
  const seated = new Set(props.crew.map((entry) => entry.member))
  const wanted = search.value.trim().toLocaleLowerCase('de')
  const found = props.candidates.filter((person) => !seated.has(person.id) && person.name.toLocaleLowerCase('de').includes(wanted))
  if (active.value !== DRIVER) return found
  return found.sort((a, b) => Number(a.may_drive === false) - Number(b.may_drive === false)) // stable: names stay in order
})

function nameAt(seat: string) {
  const entry = entryAt(seat)
  return entry ? (props.names.get(entry.member) ?? 'Eingeteilt') : ''
}
function departmentAt(seat: string) {
  if (!mixed.value) return ''
  const entry = entryAt(seat)
  return props.candidates.find((person) => person.id === entry?.member)?.department ?? ''
}
function toggleAll() {
  all.value = !all.value
  emit('show-all', all.value)
}
function free() {
  emit('change', props.crew.filter((entry) => entry.seat !== active.value))
}
function seat(person: CrewCandidate) {
  const elsewhere = person.on_vehicle && person.on_vehicle !== props.vehicleName
  if (!elsewhere) return place(person, false)
  confirm.require({
    header: 'Fahrzeug gewechselt?',
    message: `${person.name} ist schon auf ${person.on_vehicle} eingetragen. Dort endet die Zeit, sobald dieses Fahrzeug ausgerückt ist.`,
    acceptLabel: 'Ja, gewechselt',
    rejectLabel: 'Abbrechen',
    accept: () => place(person, true),
  })
}
function place(person: CrewCandidate, switched: boolean) {
  const crew = props.crew.filter((entry) => entry.seat !== active.value)
  crew.push({ seat: active.value, member: person.id, ...(switched ? { switched } : {}) })
  emit('change', crew)
  search.value = ''
  active.value = props.seats.find((next) => !crew.some((entry) => entry.seat === next.key))?.key ?? active.value
}
</script>

<style scoped src="./vehicleReport.css"></style>
<style scoped>
.crew { display: grid; gap: var(--jf-space-2); align-items: start; }
.seats { display: grid; grid-template-columns: repeat(auto-fill, minmax(min(9rem, 46%), 1fr)); gap: 0.625rem; }
.seat { display: grid; align-content: center; gap: 2px; min-height: 5.5rem; padding: var(--jf-space-1) var(--jf-space-1-5); text-align: left; }
.seat strong { font-size: var(--jf-text-lg); line-height: var(--jf-leading-tight); }
.picker { display: grid; gap: 0.625rem; padding: var(--jf-space-2); }
.picker h3 { margin: 0; font-size: var(--jf-text-lg); }
.picker ul { list-style: none; margin: 0; padding: 0; display: grid; gap: var(--jf-space-1); max-height: 24rem; overflow-y: auto; }
.person { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 0 var(--jf-space-1); width: 100%; min-height: 3.5rem; padding: var(--jf-space-0-5) 0.875rem; font-size: var(--jf-text-md); text-align: left; }
.warn { margin: 0; color: var(--jf-color-warning); font-size: var(--jf-text-sm); font-weight: var(--jf-weight-semibold); }
.person--center { justify-content: center; }
.search { min-height: 3.5rem; padding: 0 0.875rem; font: inherit; font-size: var(--jf-text-md); }
@media (min-width: 900px) {
  .crew { grid-template-columns: minmax(0, 1fr) minmax(18rem, 23rem); }
  .seats { grid-template-columns: repeat(3, minmax(0, 1fr)); }
}
</style>

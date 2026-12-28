<template>
  <AppDialog v-model:visible="visible" :header="plan.id ? 'Sitzplan bearbeiten' : 'Neuer Sitzplan'" :style="{ width: 'min(46rem, 96vw)' }">
    <form class="form" @submit.prevent="save">
      <label v-if="!plan.id" class="field">Vorlage
        <Select v-model="preset" :options="store.options.presets" option-label="name" option-value="key" @change="usePreset" />
      </label>
      <label class="field">Name<InputText v-model="name" maxlength="60" required /></label>
      <label v-if="!plan.id && owners.length > 1" class="field">Gilt für<Select v-model="owner" :options="owners" option-label="name" option-value="key" /></label>

      <fieldset v-for="row in rowCount" :key="row" class="seat-row">
        <legend>{{ row === 1 ? 'Reihe 1 (vorn)' : `Reihe ${row}` }}</legend>
        <div v-for="seat in seatsIn(row)" :key="seat.uid" class="seat">
          <InputText v-model="seat.label" maxlength="30" required :aria-label="`Bezeichnung, Reihe ${row}`" class="grow" />
          <label class="check"><Checkbox v-model="seat.respiratory" binary /> Atemschutz</label>
          <Button type="button" icon="pi pi-arrow-up" text rounded severity="secondary" :aria-label="`${seat.label || 'Platz'} nach vorn`" :disabled="isFirst(seat)" @click="move(seat, -1)" />
          <Button type="button" icon="pi pi-arrow-down" text rounded severity="secondary" :aria-label="`${seat.label || 'Platz'} nach hinten`" :disabled="isLast(seat)" @click="move(seat, 1)" />
          <Button v-if="!FIXED.includes(seat.key)" type="button" icon="pi pi-times" text rounded severity="secondary" :aria-label="`${seat.label || 'Platz'} entfernen`" @click="seats = seats.filter((entry) => entry !== seat)" />
          <span v-else class="fixed muted" title="Dieser Platz gehört in jeden Sitzplan">fest</span>
        </div>
        <Button type="button" label="Platz hinzufügen" icon="pi pi-plus" text size="small" :disabled="seats.length >= MAX_SEATS" @click="add(row)" />
      </fieldset>
      <Button v-if="rowCount < MAX_ROWS" type="button" label="Weitere Sitzreihe" icon="pi pi-plus" severity="secondary" outlined :disabled="seats.length >= MAX_SEATS" @click="add(rowCount + 1)" />
      <p class="muted">{{ seats.length }} Plätze. Auf Plätzen mit Atemschutz weist das Tablet darauf hin, wenn Nachweise fehlen.</p>

      <Message v-if="store.error" severity="error" :closable="false">{{ store.error }}</Message>
      <div class="row row--between">
        <Button v-if="plan.id" type="button" label="Löschen" severity="danger" text @click="remove" />
        <Button type="submit" label="Speichern" :loading="store.busy" />
      </div>
    </form>
  </AppDialog>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import Button from 'primevue/button'
import Checkbox from 'primevue/checkbox'
import AppDialog from '@/components/common/AppDialog.vue'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import Select from 'primevue/select'
import { useConfirm } from 'primevue/useconfirm'
import { useSeatPlansStore } from '@/stores/seatPlans'
import type { Seat, SeatPlan } from '@/types/operations'

// Limits as in operations/seats.py; the server checks them again.
const MAX_SEATS = 20
const MAX_ROWS = 6
const FIXED = ['driver', 'leader']
type EditedSeat = Seat & { uid: number }

const props = defineProps<{ plan: Partial<SeatPlan>; owners: { id: number | null; key: number; name: string }[] }>()
const visible = defineModel<boolean>('visible', { required: true })
const store = useSeatPlansStore()
const confirm = useConfirm()

let uid = 0
const edited = (list: Seat[]): EditedSeat[] => list.map((seat) => ({ ...seat, uid: uid++ }))
const preset = ref(store.options.presets[0]?.key ?? '')
const name = ref(props.plan.name ?? '')
const owner = ref(props.owners[0]?.key ?? 0)
const seats = ref<EditedSeat[]>(edited(props.plan.seats ?? []))

/** "Löschgruppenfahrzeug (Gruppe, 1/8)" is a good start for the name, the bracket is not. */
function usePreset() {
  const chosen = store.options.presets.find((entry) => entry.key === preset.value)
  if (!chosen) return
  name.value = chosen.name.split(/[,(]/)[0]?.trim() ?? ''
  seats.value = edited(chosen.seats)
}
if (!props.plan.id) usePreset()

const rowCount = computed(() => Math.max(1, ...seats.value.map((seat) => seat.row)))
const seatsIn = (row: number) => seats.value.filter((seat) => seat.row === row)
const isFirst = (seat: EditedSeat) => seat.row === 1 && seatsIn(1)[0] === seat
const isLast = (seat: EditedSeat) => seat.row === MAX_ROWS && seatsIn(MAX_ROWS).at(-1) === seat

function add(row: number) {
  seats.value = [...seats.value, { key: '', label: '', row, respiratory: false, uid: uid++ }]
}
/** One step within the row; at its end into the next one. */
function move(seat: EditedSeat, step: 1 | -1) {
  const inRow = seatsIn(seat.row)
  const neighbour = inRow[inRow.indexOf(seat) + step]
  const others = seats.value.filter((entry) => entry !== seat)
  if (neighbour) {
    others.splice(others.indexOf(neighbour) + (step === 1 ? 1 : 0), 0, seat)
    seats.value = others
    return
  }
  seat.row += step
  seats.value = step === 1 ? [seat, ...others] : [...others, seat]
}
async function save() {
  const department = props.plan.id ? (props.plan.department ?? null) : (props.owners.find((entry) => entry.key === owner.value)?.id ?? null)
  const data = [...seats.value].sort((a, b) => a.row - b.row).map(({ key, label, row, respiratory }) => ({ key, label: label.trim(), row, respiratory }))
  if (await store.save({ id: props.plan.id, department, name: name.value.trim(), seats: data })) visible.value = false
}
function remove() {
  const id = props.plan.id
  if (!id) return
  confirm.require({
    header: 'Sitzplan löschen?',
    message: 'Fahrzeuge mit diesem Plan richten sich danach wieder nach ihrer Besatzung. Vorhandene Berichte ändern sich nicht.',
    acceptLabel: 'Löschen',
    rejectLabel: 'Abbrechen',
    acceptProps: { severity: 'danger' },
    accept: async () => { if (await store.remove(id)) visible.value = false },
  })
}
</script>

<style scoped src="./operationCards.css"></style>
<style scoped>
.form { display: grid; grid-template-columns: minmax(0, 1fr); gap: var(--jf-space-1-5); }
.seat-row { display: grid; gap: var(--jf-space-1); min-width: 0; margin: 0; padding: var(--jf-space-1-5); border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-md); }
.seat-row legend { padding-inline: var(--jf-space-0-5); font-size: var(--jf-text-sm); font-weight: var(--jf-weight-semibold); }
.seat { display: flex; flex-wrap: wrap; align-items: center; gap: var(--jf-space-0-5); }
.check { display: flex; align-items: center; gap: var(--jf-space-1); min-height: var(--jf-touch-target); padding-inline: var(--jf-space-1); font-size: var(--jf-text-sm); }
.fixed { display: grid; place-items: center; width: var(--jf-touch-target); }
.form :deep(button) { min-height: var(--jf-touch-target); }
.seat :deep(button) { min-width: var(--jf-touch-target); min-height: var(--jf-touch-target); }
</style>

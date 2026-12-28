<template>
  <section class="card" aria-labelledby="op-units">
    <h2 id="op-units">Fremde Einheiten</h2>
    <ul v-if="operation.units.length" class="lines">
      <li v-for="unit in operation.units" :key="unit.id">
        <span>{{ unit.name }}<span class="muted"> · Stärke {{ unit.leaders }}/{{ unit.crew }}<template v-if="unit.respiratory">, {{ unit.respiratory }} mit Atemschutz</template></span></span>
        <Button v-if="editable" icon="pi pi-times" text rounded severity="secondary" :aria-label="`${unit.name} entfernen`" @click="store.removeLine('units', unit.id)" />
      </li>
    </ul>
    <p v-else class="muted">Andere Wehren, Rettungsdienst oder THW mit ihrer Stärke, ohne Namen.</p>
    <form v-if="editable" class="row" @submit.prevent="addUnit">
      <label class="field grow">Einheit<InputText v-model="unit.name" maxlength="60" /></label>
      <label class="field small">Führung<InputNumber v-model="unit.leaders" :min="0" :max="99" /></label>
      <label class="field small">Mannschaft<InputNumber v-model="unit.crew" :min="0" :max="999" /></label>
      <label class="field small">Atemschutz<InputNumber v-model="unit.respiratory" :min="0" :max="999" /></label>
      <Button type="submit" label="Hinzufügen" severity="secondary" outlined class="end" :disabled="!unit.name.trim() || store.busy" />
    </form>
  </section>

  <section v-if="equipmentOn || operation.equipment.length" class="card" aria-labelledby="op-equipment">
    <h2 id="op-equipment">Benutzte Geräte</h2>
    <p class="muted">Aus den Fahrzeugberichten. Beim Abschluss kommen sie auf die Prüfliste des Gerätewarts, ebenso alle benutzten Atemschutzgeräte.</p>
    <ul v-if="operation.equipment.length" class="lines">
      <li v-for="line in operation.equipment" :key="line.id">
        <span>{{ line.asset_ref.name }}<span class="muted"> · {{ line.asset_ref.number }}</span></span>
        <Button v-if="editable" icon="pi pi-times" text rounded severity="secondary" :aria-label="`${line.asset_ref.name} entfernen`" @click="store.removeLine('equipment', line.id)" />
      </li>
    </ul>
    <form v-if="editable && equipmentOn" class="row" @submit.prevent="addEquipment">
      <InputText v-model="code" class="grow" placeholder="Nummer oder Barcode" aria-label="Gerät über Nummer oder Barcode hinzufügen" />
      <Button type="submit" label="Hinzufügen" severity="secondary" outlined :disabled="!code.trim() || store.busy" />
    </form>
  </section>

  <section class="card" aria-labelledby="op-diary">
    <h2 id="op-diary">Einsatztagebuch</h2>
    <ol v-if="operation.diary.length" class="lines">
      <li v-for="entry in operation.diary" :key="entry.id"><span><span class="muted">{{ formatTime(entry.at) }}<template v-if="entry.sender"> · {{ entry.sender }}</template></span><br>{{ entry.message }}</span></li>
    </ol>
    <p v-else class="muted">Noch keine Meldung.</p>
    <form v-if="editable" class="row" @submit.prevent="addDiary">
      <InputText v-model="message" class="grow" placeholder="Meldung" aria-label="Meldung ins Einsatztagebuch" />
      <Button type="submit" label="Eintragen" severity="secondary" outlined :disabled="!message.trim() || store.busy" />
    </form>
  </section>
</template>

<script setup lang="ts">
import { computed, reactive, ref } from 'vue'
import Button from 'primevue/button'
import InputNumber from 'primevue/inputnumber'
import InputText from 'primevue/inputtext'
import { formatTime } from '@/api/operations'
import { moduleEnabled } from '@/composables/useClientConfiguration'
import { useOperationsStore } from '@/stores/operations'
import type { Operation } from '@/types/operations'

defineProps<{ operation: Operation; editable: boolean }>()
const store = useOperationsStore()
const equipmentOn = computed(() => moduleEnabled('equipment'))
const unit = reactive({ name: '', leaders: 0, crew: 0, respiratory: 0 })
const code = ref('')
const message = ref('')

async function addUnit() {
  if (await store.addLine('units', { ...unit, name: unit.name.trim() })) Object.assign(unit, { name: '', leaders: 0, crew: 0, respiratory: 0 })
}
async function addEquipment() {
  if (await store.addEquipmentByCode(code.value.trim())) code.value = ''
}
async function addDiary() {
  if (await store.addDiary({ message: message.value.trim() })) message.value = ''
}
</script>

<style scoped src="./operationCards.css"></style>
<style scoped>
.small { flex: 0 1 6.5rem; }
.end { align-self: end; }
ol.lines { padding-left: 0; }
</style>

<template>
  <AppDialog :visible="visible" :header="row ? 'Bedarf ändern' : 'Funktion hinzufügen'" :style="{ width: 'min(32rem, 96vw)' }" @update:visible="emit('update:visible', $event)">
    <form class="form" @submit.prevent="save">
      <label class="field" for="function-name">Funktion<InputText id="function-name" v-model="name" maxlength="80" required placeholder="z. B. Atemschutz" /></label>
      <label class="field" for="function-needed">So viele Personen braucht ihr<InputNumber v-model="needed" input-id="function-needed" :min="0" :max="500" show-buttons /></label>
      <label class="field" for="function-types">Nötige Nachweise
        <MultiSelect v-model="types" input-id="function-types" :options="qualifications.qualificationTypes" option-label="name" option-value="id" filter display="chip" placeholder="Auswählen" />
        <small class="muted">Gezählt wird, wer alle davon gültig hat. Eine höhere Qualifikation zählt mit.</small>
      </label>
      <label v-if="!row && options.length > 1" class="field" for="function-department">Abteilung<Select v-model="department" input-id="function-department" :options="options" option-label="name" option-value="id" /></label>
      <p v-if="hiddenMedical" class="muted">Zu dieser Funktion gehört ein medizinischer Nachweis, den du nicht sehen darfst. Die Nachweise kann nur jemand mit Gesundheitsrecht ändern.</p>
      <p v-if="store.error" class="error" role="alert">{{ store.error }}</p>
      <div class="actions">
        <Button v-if="row" :label="confirming ? 'Wirklich löschen?' : 'Löschen'" type="button" severity="danger" text :loading="store.busy && confirming" @click="remove" />
        <Button type="submit" label="Speichern" :disabled="!name.trim() || (!types.length && !hiddenMedical)" :loading="store.busy" />
      </div>
    </form>
  </AppDialog>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import Button from 'primevue/button'
import AppDialog from '@/components/common/AppDialog.vue'
import InputNumber from 'primevue/inputnumber'
import InputText from 'primevue/inputtext'
import MultiSelect from 'primevue/multiselect'
import Select from 'primevue/select'
import { useDepartmentsStore } from '@/stores/departments'
import { useQualificationsStore } from '@/stores/qualifications'
import { useReadinessStore } from '@/stores/readiness'
import type { FunctionRow } from '@/types/readiness'

const props = defineProps<{ visible: boolean; row: FunctionRow | null }>()
const emit = defineEmits<{ 'update:visible': [visible: boolean] }>()
const store = useReadinessStore()
const qualifications = useQualificationsStore()
const departments = useDepartmentsStore()
const name = ref(props.row?.name ?? '')
const needed = ref(props.row?.needed ?? 1)
const types = ref<number[]>(props.row?.types.map((type) => type.id) ?? [])
const confirming = ref(false)
const options = computed(() => departments.activeDepartments)
const department = ref<number | null>(options.value[0]?.id ?? null)
/** Saving the visible types would silently drop the hidden one, so the list then stays as it is. */
const hiddenMedical = computed(() => Boolean(props.row?.provisional))

async function save() {
  const data = { name: name.value.trim(), needed: needed.value ?? 0, department: department.value!, types: types.value }
  const sent = props.row ? { name: data.name, needed: data.needed, ...(hiddenMedical.value ? {} : { types: data.types }) } : data
  if (await store.saveFunction(sent as typeof data, props.row?.id)) emit('update:visible', false)
}
async function remove() {
  if (!confirming.value) return void (confirming.value = true)
  if (props.row && await store.removeFunction(props.row.id)) emit('update:visible', false)
}
onMounted(() => qualifications.fetchQualificationTypes())
</script>

<style scoped>
.form { display: grid; gap: var(--jf-space-2); }
.field { display: grid; gap: var(--jf-space-0-5); font-size: var(--jf-text-sm); font-weight: var(--jf-weight-semibold); }
.muted { margin: 0; color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); font-weight: 400; }
.error { margin: 0; color: var(--jf-color-danger); font-size: var(--jf-text-sm); }
.actions { display: flex; justify-content: flex-end; gap: var(--jf-space-1); }
</style>

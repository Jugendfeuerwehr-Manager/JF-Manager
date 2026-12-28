<template>
  <AppDialog visible header="Folien für den Jahresbericht" :style="{ width: '32rem' }" @update:visible="emit('close')">
    <div class="content">
      <p class="note">
        Eine fertige PowerPoint-Präsentation mit Mitgliederzahlen, Teilnahme und Abzeichen, mit Diagrammen und Notizen
        zum Vortragen, ohne Namen. Sie umfasst immer ein ganzes Kalenderjahr; die Filter der Auswertung gelten hier nicht.
      </p>
      <div class="fields">
        <label v-if="departments.length > 1">Abteilung
          <select v-model.number="department">
            <option v-for="entry in departments" :key="entry.id" :value="entry.id">{{ entry.name }}</option>
          </select>
        </label>
        <label>Berichtsjahr
          <select v-model.number="year">
            <option v-for="option in years" :key="option" :value="option">{{ option }}</option>
          </select>
        </label>
      </div>
      <p v-if="failed && store.error" role="alert" class="error"><i class="pi pi-exclamation-triangle" aria-hidden="true"></i> {{ store.error }}</p>
    </div>
    <template #footer>
      <Button label="Abbrechen" severity="secondary" outlined @click="emit('close')" />
      <Button label="Herunterladen" icon="pi pi-download" :loading="store.creatingSlides" @click="download" />
    </template>
  </AppDialog>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import Button from 'primevue/button'
import AppDialog from '@/components/common/AppDialog.vue'
import { useAnnualReportStore } from '@/stores/annualReport'
import type { Department } from '@/types/departments'
import { mainYear, reportYears, type ReportPeriod } from '@/utils/reportPeriod'

const props = defineProps<{
  /** Those whose annual report the person may see; at least one. */
  departments: Department[]
  activeDepartment: number | null
  period: ReportPeriod | null
}>()
const emit = defineEmits<{ close: [] }>()

const store = useAnnualReportStore()
const years = reportYears()
const suggested = props.period ? mainYear(props.period) : years[0]!
const year = ref(years.includes(suggested) ? suggested : years[0]!)
const department = ref(props.activeDepartment ?? props.departments[0]!.id)
// The store is shared with the page of the annual report, whose errors do not belong here.
const failed = ref(false)

async function download() {
  failed.value = false
  const created = await store.downloadSlides(department.value, year.value)
  if (created) return emit('close')
  failed.value = true
}
</script>

<style scoped>
.content { display: flex; flex-direction: column; gap: var(--jf-space-2); }
.fields { display: flex; flex-wrap: wrap; gap: var(--jf-space-1-5); }
label { display: flex; flex: 1 1 10rem; flex-direction: column; gap: var(--jf-space-0-5); min-width: 0; font-size: var(--jf-text-sm); color: var(--jf-color-text-muted); }
select { width: 100%; min-height: var(--jf-touch-target); box-sizing: border-box; padding: 0 var(--jf-space-1); border: 1px solid var(--p-form-field-border-color); border-radius: var(--jf-radius-md); background: var(--p-form-field-background); color: var(--jf-color-text); font: inherit; font-size: 1rem; }
select:focus-visible { outline: var(--jf-focus-ring); outline-offset: 1px; }
.note { margin: 0; font-size: var(--jf-text-sm); color: var(--jf-color-text-muted); }
.error { margin: 0; color: var(--jf-color-danger); }
</style>

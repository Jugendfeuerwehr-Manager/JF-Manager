<template>
  <section class="adm-table-wrap" aria-label="Aktivitäten Anzahl">
    <table class="adm-table">
      <thead>
        <tr><th scope="col">Aktivitäten Anzahl</th><th scope="col">Wert</th></tr>
      </thead>
      <tbody>
        <tr v-for="count in counts" :key="count.key">
          <th scope="row">
            {{ count.label }}
            <span class="source">
              {{ source(count) }}
              <button v-if="editable && count.manual !== null && count.computed !== null" type="button" class="reset" @click="emit('count', { [count.key]: null })">
                {{ count.computed }} aus den Diensten übernehmen
              </button>
            </span>
          </th>
          <td>
            <div class="value">
              <input
                v-if="editable"
                type="number"
                min="0"
                class="adm-input number"
                :value="count.value ?? ''"
                :aria-label="count.label"
                @change="change(count, $event.target as HTMLInputElement)"
              />
              <CopyValue v-if="count.value !== null" :value="count.value" />
              <template v-else-if="!editable">–</template>
            </div>
          </td>
        </tr>
      </tbody>
    </table>
  </section>
</template>

<script setup lang="ts">
import CopyValue from '@/components/membership/atoms/CopyValue.vue'
import '@/components/admissions/atoms/admInput.css'
import '@/components/admissions/atoms/admPage.css'
import type { ReportCount } from '@/types/membership'

defineProps<{ counts: ReportCount[]; editable: boolean }>()
const emit = defineEmits<{ count: [counts: Record<string, number | null>] }>()

const HINTS: Record<string, string> = {
  duration: 'ohne Vor- und Nachbereitung',
  preparation: 'schätzen und von Hand eintragen',
  day_events: 'Tage zusätzlich zu den Gruppenabenden, z. B. Zeltlager',
  other_hours: 'z. B. Besprechungen, Verwaltung, Fortbildung; von Hand eintragen'
}

function source({ key, manual, computed }: ReportCount) {
  const origin = manual !== null ? 'von Hand' : computed !== null ? 'aus den Diensten' : 'offen'
  return HINTS[key] ? `${origin} · ${HINTS[key]}` : origin
}

/** An emptied field takes the own value back. */
function change(count: ReportCount, field: HTMLInputElement) {
  const value = field.value === '' ? null : Math.max(0, Math.round(Number(field.value)))
  if (value === null) field.value = String(count.computed ?? '')
  emit('count', { [count.key]: value })
}
</script>

<style scoped>
th[scope='row'] { min-width: 12rem; font-weight: normal; color: var(--jf-color-text); }
.source { display: block; color: var(--jf-color-text-muted); }
.value { display: flex; align-items: center; gap: var(--jf-space-2); }
.number { flex: none; width: 6rem; }
.reset { min-height: var(--jf-touch-target, 44px); padding: 0; border: 0; background: none; color: var(--jf-color-primary); font: inherit; text-decoration: underline; cursor: pointer; }
@media (max-width: 640px) {
  th[scope='row'] { min-width: 0; }
  .value { gap: 0; }
  .number { width: 4.5rem; }
}
</style>

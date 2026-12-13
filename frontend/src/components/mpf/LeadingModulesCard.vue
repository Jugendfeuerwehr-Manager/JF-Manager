<template>
  <section class="card" aria-labelledby="leading-title">
    <h2 id="leading-title">Ablösung: im JF Manager führend</h2>
    <p class="muted">
      Angehakte Bereiche werden nur noch im JF Manager gepflegt. Der Connector setzt sie in MPF für alle Benutzer außer
      MPF-Administratoren auf „nur lesen“ und merkt sich die bisherigen Rechte. Haken entfernen stellt sie wieder her.
      Passwörter und Konten bleiben unberührt.
    </p>
    <p v-if="error" class="error">{{ error }}</p>
    <div v-if="data" class="grid">
      <label v-for="m in data.available" :key="m.code" class="item">
        <Checkbox v-model="picked" :value="m.code" :input-id="`lead-${m.code}`" />
        <span>
          {{ m.label }} <span class="muted">({{ m.code }})</span>
          <small v-if="applied(m.code)" class="state">in MPF: {{ applied(m.code)!.rows }} Rechte bei {{ applied(m.code)!.users }} Benutzern auf „nur lesen“</small>
          <small v-else-if="data.modules.includes(m.code)" class="state">wartet auf den nächsten Vollabgleich</small>
        </span>
      </label>
    </div>
    <div class="actions">
      <span v-if="data?.applied.at" class="muted">Zuletzt umgesetzt: {{ new Date(data.applied.at).toLocaleString('de-DE') }}</span>
      <Button label="Speichern" size="small" :disabled="!dirty" :loading="busy" @click="save" />
    </div>
  </section>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import Button from 'primevue/button'
import Checkbox from 'primevue/checkbox'
import { useConfirm } from 'primevue/useconfirm'
import { mpfConnectionApi, type LeadingModules } from '@/api/mpfConnection'
import { getApiErrorMessage } from '@/utils/apiError'

const props = defineProps<{ jobId: number }>()
const confirm = useConfirm()
const data = ref<LeadingModules | null>(null)
const picked = ref<string[]>([])
const busy = ref(false)
const error = ref('')
const dirty = computed(() => JSON.stringify([...picked.value].sort()) !== JSON.stringify(data.value?.modules ?? []))
const applied = (code: string) => data.value?.applied.modules?.[code]

async function load() {
  try {
    data.value = (await mpfConnectionApi.leading(props.jobId)).data
    picked.value = [...data.value.modules]
    error.value = ''
  } catch (e) {
    error.value = getApiErrorMessage(e, 'Konnte nicht geladen werden.')
  }
}

function save() {
  const added = picked.value.filter((c) => !data.value?.modules.includes(c))
  confirm.require({
    header: 'Führende Bereiche ändern?',
    message: added.length
      ? `In MPF werden ${added.join(', ')} für alle Benutzer außer Administratoren auf „nur lesen“ gesetzt.`
      : 'Die bisherigen Rechte in MPF werden für die abgewählten Bereiche wiederhergestellt.',
    acceptLabel: 'Speichern',
    rejectLabel: 'Abbrechen',
    accept: async () => {
      busy.value = true
      try {
        data.value = (await mpfConnectionApi.setLeading(props.jobId, picked.value)).data
        picked.value = [...data.value.modules]
      } catch (e) {
        error.value = getApiErrorMessage(e, 'Nicht gespeichert.')
      } finally {
        busy.value = false
      }
    },
  })
}

onMounted(load)
</script>

<style scoped>
.card { display: grid; gap: var(--jf-space-1-5); padding: var(--jf-space-2); border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-lg); background: var(--jf-color-card); }
.card h2 { margin: 0; font-size: var(--jf-text-lg); }
.muted { margin: 0; color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); }
.error { margin: 0; color: var(--jf-color-danger); font-size: var(--jf-text-sm); }
.grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(min(16rem, 100%), 1fr)); gap: var(--jf-space-1); }
.item { display: flex; gap: var(--jf-space-1); align-items: flex-start; min-height: 2.75rem; font-size: var(--jf-text-sm); cursor: pointer; }
.state { display: block; color: var(--jf-color-text-muted); }
.actions { display: flex; flex-wrap: wrap; gap: var(--jf-space-1); align-items: center; justify-content: space-between; }
</style>

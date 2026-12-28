<template>
  <section class="card" aria-labelledby="blocks-title">
    <div class="row row--between">
      <h2 id="blocks-title">Textbausteine</h2>
      <Button v-if="owners.length" label="Neuer Textbaustein" icon="pi pi-plus" severity="secondary" outlined @click="edit()" />
    </div>
    <p class="muted">Vorgefertigte Sätze für den Gesamtbericht. Hat eine Abteilung eigene Bausteine, gelten nur diese.</p>
    <ul v-if="store.textBlocks.length" class="lines">
      <li v-for="block in store.textBlocks" :key="block.id">
        <span><strong>{{ block.title }}</strong><span class="muted"> · {{ block.kinds.join(', ') || 'alle Einsatzarten' }} · {{ ownerName(block.department) }}<template v-if="block.in_suggestion"> · im Vorschlag</template></span><br>{{ block.text }}</span>
        <Button v-if="owners.some((owner) => owner.id === block.department)" icon="pi pi-pencil" text rounded severity="secondary" :aria-label="`${block.title} bearbeiten`" @click="edit(block)" />
      </li>
    </ul>
    <AppDialog v-model:visible="open" :header="form.id ? 'Textbaustein bearbeiten' : 'Neuer Textbaustein'" :style="{ width: 'min(36rem, 96vw)' }">
      <form class="form" @submit.prevent="save">
        <label class="field">Titel<InputText v-model="form.title" maxlength="60" required /></label>
        <label class="field">Text<Textarea v-model="form.text" rows="4" auto-resize required /></label>
        <p class="muted">Platzhalter: <template v-for="(label, key) in store.options.placeholders" :key="key"><button type="button" class="placeholder" :title="label" @click="insert(String(key))">{{ token(String(key)) }}</button>{{ ' ' }}</template>oder der Schlüssel einer Frage. Fehlt die Angabe, steht im Bericht „…“.</p>
        <div class="field">Nur bei diesen Einsatzarten<ChoiceChips v-model="form.kinds" label="Einsatzarten" :options="kinds" multiple /></div>
        <label class="check"><Checkbox v-model="form.in_suggestion" binary /> In den vorgeschlagenen Bericht übernehmen</label>
        <label v-if="!form.id && owners.length > 1" class="field">Gilt für<Select v-model="form.department" :options="owners" option-label="name" option-value="id" /></label>
        <label class="field">Reihenfolge<InputNumber v-model="form.sort_order" :min="0" :max="9999" /></label>
        <Message v-if="store.error" severity="error" :closable="false">{{ store.error }}</Message>
        <div class="row row--between">
          <Button v-if="form.id && mayDelete" type="button" label="Löschen" severity="danger" text @click="remove" />
          <Button type="submit" label="Speichern" :loading="store.busy" />
        </div>
      </form>
    </AppDialog>
  </section>
</template>

<script setup lang="ts">
import { computed, reactive, ref } from 'vue'
import Button from 'primevue/button'
import Checkbox from 'primevue/checkbox'
import AppDialog from '@/components/common/AppDialog.vue'
import InputNumber from 'primevue/inputnumber'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import Select from 'primevue/select'
import Textarea from 'primevue/textarea'
import ChoiceChips from '@/components/operations/atoms/ChoiceChips.vue'
import { useAuthStore } from '@/stores/auth'
import { useReportTemplatesStore } from '@/stores/reportTemplates'
import type { ReportTextBlock } from '@/types/operations'

const props = defineProps<{ owners: { id: number | null; name: string }[] }>()
const store = useReportTemplatesStore()
const open = ref(false)
const mayDelete = computed(() => useAuthStore().hasPerm('operations.delete_reporttextblock'))
const kinds = computed(() => [...new Set(store.templates.filter((template) => template.kind === 'total' && !template.is_default).map((template) => template.name))])
const EMPTY = { id: undefined, department: null, title: '', text: '', kinds: [], in_suggestion: false, sort_order: 100 }
const form = reactive<Omit<ReportTextBlock, 'id'> & { id?: number }>({ ...EMPTY, kinds: [] })

const ownerName = (id: number | null) => (id === null ? 'Organisation' : (store.options.departments.find((department) => department.id === id)?.name ?? 'andere Abteilung'))
function edit(block?: ReportTextBlock) {
  store.error = null
  Object.assign(form, block ? { ...block, kinds: [...block.kinds] } : { ...EMPTY, kinds: [], department: props.owners[0]?.id ?? null })
  open.value = true
}
const token = (key: string) => `{${key}}`
function insert(key: string) {
  form.text += token(key)
}
async function save() {
  if (await store.saveTextBlock({ ...form })) open.value = false
}
async function remove() {
  if (form.id && (await store.removeTextBlock(form.id))) open.value = false
}
</script>

<style scoped src="./operationCards.css"></style>
<style scoped>
.form { display: grid; gap: var(--jf-space-1-5); }
.check { display: flex; align-items: center; gap: var(--jf-space-1); min-height: var(--jf-touch-target); font-size: var(--jf-text-sm); }
.placeholder { min-height: 2rem; padding: 0 var(--jf-space-1); border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-sm); background: var(--jf-color-ground); color: var(--jf-color-text); font: inherit; font-size: var(--jf-text-xs); cursor: pointer; }
</style>

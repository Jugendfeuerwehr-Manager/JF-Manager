<template>
  <div class="fields">
    <p class="fields__intro">Diese Angaben kennt der JF-Manager nicht. Trage sie für dieses Dokument ein.</p>

    <div v-for="field in fields" :key="field.key" class="fields__field">
      <div class="fields__head">
        <label :for="entries[field.key]!.mode === 'shared' ? `custom-${field.key}` : undefined">{{ customFieldLabel(field.key) }}</label>
        <SegmentedControl
          v-if="recipients.length > 1"
          :model-value="entries[field.key]!.mode"
          :options="MODES"
          :label="`${customFieldLabel(field.key)} ausfüllen`"
          @update:model-value="(mode) => setMode(field.key, mode)"
        />
      </div>
      <Textarea
        v-if="entries[field.key]!.mode === 'shared'"
        :id="`custom-${field.key}`"
        :model-value="entries[field.key]!.shared"
        :maxlength="MAX_ENTRY_LENGTH"
        rows="1"
        auto-resize
        fluid
        @update:model-value="(value) => update(field.key, { shared: value ?? '' })"
      />
      <small v-else>Unten in der Tabelle, für jedes Mitglied einzeln.</small>
      <small v-if="field.similar">Kommt dir das Feld unbekannt vor? Vielleicht ist in der Vorlage „{{ field.similar }}“ gemeint.</small>
    </div>

    <template v-if="individual.length">
      <p class="fields__hint">
        <strong>Werte aus Excel übernehmen:</strong> dort die Zellen kopieren, hier in das erste Feld klicken und einfügen.
        Die Reihenfolge muss zu den Mitgliedern in der Tabelle passen.
      </p>
      <Message v-if="pasteNote" :severity="pasteNote.fits ? 'success' : 'warn'" :closable="false">{{ pasteNote.text }}</Message>
      <CustomFieldGrid :fields="individual" :recipients="recipients" :entries="entries" @change="onCells" @pasted="onPasted" />
    </template>
  </div>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import Message from 'primevue/message'
import Textarea from 'primevue/textarea'
import SegmentedControl from '@/components/common/SegmentedControl.vue'
import CustomFieldGrid, { type CellChange } from '@/components/documents/molecules/CustomFieldGrid.vue'
import type { CustomFieldEntry, DocumentCustomField, DocumentRecipient } from '@/types/documents'
import { customFieldLabel, MAX_ENTRY_LENGTH } from '@/utils/customFields'

const MODES: { value: CustomFieldEntry['mode']; label: string }[] = [
  { value: 'shared', label: 'Für alle gleich' },
  { value: 'individual', label: 'Je Mitglied' },
]

const props = defineProps<{ fields: DocumentCustomField[]; recipients: DocumentRecipient[] }>()
/** By field name; holds an entry for every field. */
const entries = defineModel<Record<string, CustomFieldEntry>>('entries', { required: true })

const pasteNote = ref<{ fits: boolean; text: string } | null>(null)
const individual = computed(() => props.fields.filter((field) => entries.value[field.key]!.mode === 'individual'))

function update(key: string, change: Partial<CustomFieldEntry>) {
  entries.value = { ...entries.value, [key]: { ...entries.value[key]!, ...change } }
}

/** The common content becomes the starting point, so that only the exceptions need typing. */
function setMode(key: string, mode: CustomFieldEntry['mode']) {
  const entry = entries.value[key]!
  pasteNote.value = null
  if (mode === 'shared' || !entry.shared) {
    update(key, { mode })
    return
  }
  const filled = props.recipients.map(({ id }) => [id, entry.individual[id] || entry.shared])
  update(key, { mode, individual: { ...entry.individual, ...Object.fromEntries(filled) } })
}

function onCells(changes: CellChange[]) {
  const next = { ...entries.value }
  for (const { key, member, value } of changes) {
    const entry = next[key]!
    next[key] = { ...entry, individual: { ...entry.individual, [member]: value } }
  }
  entries.value = next
}

function onPasted({ rows, extraRows, extraColumns }: { rows: number; extraRows: number; extraColumns: number }) {
  const outside = [
    ...(extraRows ? [extraRows === 1 ? '1 Zeile' : `${extraRows} Zeilen`] : []),
    ...(extraColumns ? [extraColumns === 1 ? '1 Spalte' : `${extraColumns} Spalten`] : []),
  ]
  const filled = `${rows} ${rows === 1 ? 'Zeile' : 'Zeilen'} eingefügt.`
  pasteNote.value = outside.length
    ? { fits: false, text: `${filled} Nicht in die Tabelle gepasst: ${outside.join(' und ')}. Bitte prüfe, ob die Werte beim richtigen Mitglied stehen.` }
    : { fits: true, text: filled }
}
</script>

<style scoped>
.fields {
  display: flex;
  flex-direction: column;
  gap: var(--jf-space-2);
}

.fields__intro,
.fields__hint { margin: 0; }

.fields__hint { font-size: var(--jf-text-sm); }

.fields__field {
  display: flex;
  flex-direction: column;
  gap: var(--jf-space-0-5);
}

.fields__head {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: var(--jf-space-0-5) var(--jf-space-2);
}

.fields__head label { font-weight: var(--jf-weight-semibold); }

.fields small {
  font-size: var(--jf-text-sm);
  color: var(--jf-color-text-muted);
}
</style>

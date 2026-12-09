<template>
  <div class="batch">
    <div class="batch__all" role="group" aria-label="Für alle gewählten Stücke">
      <span class="batch__all-label">Für alle:</span>
      <Select
        :model-value="null"
        :options="choices"
        option-label="label"
        option-value="code"
        placeholder="Prüfart setzen"
        aria-label="Prüfart für alle setzen"
        class="batch__all-type"
        @update:model-value="applyType"
      />
      <Button label="Alle bestanden" icon="pi pi-check" size="small" severity="success" outlined @click="setResultForAll(entries, 'passed')" />
      <Button label="Alle Mängel" icon="pi pi-times" size="small" severity="danger" outlined @click="setResultForAll(entries, 'failed')" />
      <span class="batch__counts" aria-live="polite">
        {{ summary.included }} gewählt · <span class="ok">{{ summary.passed }} bestanden</span> · <span class="bad">{{ summary.failed }} Mängel</span>
        <template v-if="summary.extra"> · + {{ summary.extra }} Zusatzeinträge</template>
        <template v-if="summary.withoutType"> · <span class="bad">{{ summary.withoutType }} ohne Prüfart</span></template>
      </span>
    </div>

    <ul class="rows">
      <li v-for="entry in entries" :key="entry.asset.id" class="row" :class="{ 'row--off': !entry.include, 'row--failed': entry.include && entry.result === 'failed' }">
        <Checkbox v-model="entry.include" binary :input-id="`batch-${entry.asset.id}`" :aria-label="`${entry.asset.name} ${entry.asset.number} übernehmen`" />
        <label :for="`batch-${entry.asset.id}`" class="row__asset">
          <span class="row__name">{{ entry.asset.name }} <span class="mono">{{ [entry.asset.group.code, entry.asset.number].filter(Boolean).join('-') }}</span><template v-if="entry.asset.size"> · {{ entry.asset.size }}</template></span>
          <span class="muted">
            <template v-if="entry.code">Code {{ entry.code }}</template><template v-else>Barcode {{ entry.asset.barcode || '–' }}</template><template v-if="entry.asset.place_label"> · {{ entry.asset.place_label }}</template>
          </span>
          <span v-if="entry.line" class="row__line" :title="entry.line">„{{ entry.line }}“</span>
          <span v-if="entry.summary" class="row__summary">Im Bericht: {{ entry.summary }}</span>
          <span v-if="entry.holderMismatch" class="row__warn">
            <i class="pi pi-exclamation-triangle" aria-hidden="true"></i> Bei uns ausgegeben an {{ entry.holderMismatch }} – im Bericht steht ein anderer Name
          </span>
        </label>
        <Select
          v-model="entry.typeId"
          :options="typeOptions(entry)"
          option-label="label"
          option-value="id"
          placeholder="Prüfart"
          :disabled="!entry.include"
          :invalid="entry.include && !entry.typeId"
          :aria-label="`Prüfart für ${entry.asset.name}`"
          class="row__type"
        />
        <div class="result" role="radiogroup" :aria-label="`Ergebnis für ${entry.asset.name}`">
          <button type="button" role="radio" class="result__btn result__btn--ok" :aria-checked="entry.result === 'passed'" :disabled="!entry.include" @click="entry.result = 'passed'">
            <i class="pi pi-check" aria-hidden="true"></i>Bestanden
          </button>
          <button type="button" role="radio" class="result__btn result__btn--bad" :aria-checked="entry.result === 'failed'" :disabled="!entry.include" @click="entry.result = 'failed'">
            <i class="pi pi-times" aria-hidden="true"></i>Mängel
          </button>
        </div>
        <label v-if="entry.alsoTypeId" class="row__also">
          <Checkbox v-model="entry.alsoInclude" binary :input-id="`also-${entry.asset.id}`" :disabled="!entry.include" />
          <span>auch {{ typeName(entry, entry.alsoTypeId) }} erfassen (laut Bericht ausgeführt)</span>
        </label>
        <InputText
          v-if="entry.include && (entry.result === 'failed' || entry.notes)"
          v-model="entry.notes"
          :placeholder="entry.result === 'failed' ? 'Welche Mängel?' : 'Bemerkung'"
          :aria-label="`Bemerkung zu ${entry.asset.name}`"
          class="row__notes"
        />
      </li>
    </ul>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import Button from 'primevue/button'
import Checkbox from 'primevue/checkbox'
import InputText from 'primevue/inputtext'
import Select from 'primevue/select'
import { useToast } from 'primevue/usetoast'
import type { BatchEntry } from '@/types/equipment'
import { formatDay } from '@/utils/equipmentDue'
import { counts, setResultForAll, setTypeForAll, typeChoices } from '@/utils/inspectionBatch'

const entries = defineModel<BatchEntry[]>('entries', { required: true })
const toast = useToast()

const summary = computed(() => counts(entries.value))
const choices = computed(() =>
  typeChoices(entries.value).map((c) => ({ code: c.code, label: `${c.name} (${c.count === summary.value.included ? 'alle' : c.count})` }))
)

function typeOptions(entry: BatchEntry) {
  return entry.asset.types.map((t) => ({
    id: t.id,
    label: t.due_date ? `${t.name} · ${t.overdue ? 'überfällig' : 'fällig'} ${formatDay(t.due_date)}` : t.name,
  }))
}

function typeName(entry: BatchEntry, id: number) {
  return entry.asset.types.find((t) => t.id === id)?.name ?? 'Zusatzeintrag'
}

function applyType(code: string | null) {
  if (!code) return
  const missing = setTypeForAll(entries.value, code)
  if (missing) toast.add({ severity: 'info', summary: `${missing} Stück(e) kennen diese Prüfart nicht`, detail: 'Dort bitte selbst wählen.', life: 4000 })
}
</script>

<style scoped>
.batch { display: grid; gap: var(--jf-space-1-5); }
.batch__all { display: flex; flex-wrap: wrap; align-items: center; gap: var(--jf-space-1); padding: var(--jf-space-1) var(--jf-space-1-5); border-radius: var(--jf-radius-md); background: var(--jf-color-ground); }
.batch__all-label { font-size: var(--jf-text-sm); font-weight: var(--jf-weight-semibold); }
.batch__all-type { min-width: 14rem; }
.batch__counts { margin-left: auto; font-size: var(--jf-text-sm); color: var(--jf-color-text-muted); }
.ok { color: var(--jf-color-success); font-weight: var(--jf-weight-semibold); }
.bad { color: var(--jf-color-danger); font-weight: var(--jf-weight-semibold); }
.rows { list-style: none; margin: 0; padding: 0; display: grid; gap: var(--jf-space-1); }
.row { display: grid; grid-template-columns: auto minmax(0, 1fr) minmax(12rem, 16rem) auto; align-items: center; gap: var(--jf-space-1) var(--jf-space-1-5); padding: var(--jf-space-1) var(--jf-space-1-5); border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-md); background: var(--jf-color-card); }
.row--off { opacity: 0.6; }
.row--failed { border-color: var(--jf-color-danger); }
.row__asset { display: grid; gap: 2px; min-width: 0; cursor: pointer; }
.row__name { font-weight: var(--jf-weight-semibold); }
.row__line { font-size: var(--jf-text-xs); color: var(--jf-color-text-muted); font-style: italic; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.row__type { width: 100%; }
.row__summary { font-size: var(--jf-text-xs); color: var(--jf-color-text-muted); }
.row__warn { display: inline-flex; gap: 4px; align-items: baseline; font-size: var(--jf-text-xs); color: var(--jf-color-warning); font-weight: var(--jf-weight-semibold); }
.row__also { grid-column: 2 / -1; display: inline-flex; align-items: center; gap: var(--jf-space-1); font-size: var(--jf-text-sm); }
.row__notes { grid-column: 2 / -1; }
.mono { font-family: ui-monospace, Consolas, monospace; font-size: var(--jf-text-xs); color: var(--jf-color-text-muted); font-weight: var(--jf-weight-regular, 400); }
.muted { font-size: var(--jf-text-xs); color: var(--jf-color-text-muted); }
.result { display: inline-flex; border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-md); overflow: hidden; }
.result__btn { display: inline-flex; align-items: center; gap: 6px; min-height: 2.5rem; padding: 0 var(--jf-space-1-5); border: 0; background: var(--jf-color-card); color: var(--jf-color-text-muted); font: inherit; font-size: var(--jf-text-sm); cursor: pointer; }
.result__btn + .result__btn { border-left: 1px solid var(--jf-color-border); }
.result__btn:focus-visible { outline: var(--jf-focus-ring); outline-offset: -2px; }
.result__btn:disabled { cursor: default; }
.result__btn--ok[aria-checked='true'] { background: var(--jf-color-success-surface); color: var(--jf-color-success); font-weight: var(--jf-weight-semibold); }
.result__btn--bad[aria-checked='true'] { background: var(--jf-color-danger-surface); color: var(--jf-color-danger); font-weight: var(--jf-weight-semibold); }
@media (max-width: 760px) {
  .row { grid-template-columns: auto minmax(0, 1fr); }
  .row__type, .result, .row__notes { grid-column: 1 / -1; }
  .result { justify-self: stretch; }
  .result__btn { flex: 1; justify-content: center; }
  .batch__counts { margin-left: 0; flex-basis: 100%; }
}
</style>

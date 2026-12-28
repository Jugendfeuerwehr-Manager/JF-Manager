<template>
  <div class="awards">
    <OverviewHeader eyebrow="Mitglieder" title="Ehrungen & Beförderungen" :subtitle="`Wer im Jahr ${year} fällig ist – berechnet aus den Regeln. Eintragen schreibt den Werdegang.`">
      <template #badge><MpfSyncedBadge /></template>
      <template #actions>
        <label class="year">
          <span>Jahr</span>
          <InputNumber v-model="year" :use-grouping="false" :min="2000" :max="2100" show-buttons input-id="awards-year" @update:model-value="load" />
        </label>
      </template>
    </OverviewHeader>
    <section class="card" aria-label="Fällige Ehrungen und Beförderungen">

      <StateView v-if="state" :kind="state" @retry="load" />
      <template v-else>
        <div class="tabs" role="group" aria-label="Art">
          <button v-for="tab in tabs" :key="tab.key" type="button" class="tab" :aria-pressed="kind === tab.key" @click="kind = tab.key">
            {{ tab.label }} <span class="count">{{ count(tab.key) }}</span>
          </button>
        </div>
        <p v-if="!visible.length" class="muted">Für {{ year }} ist niemand fällig.</p>
        <p v-if="incomplete" class="hint">
          <i class="pi pi-info-circle" aria-hidden="true"></i>
          Bei {{ incomplete }} Mitglied{{ incomplete === 1 ? '' : 'ern' }} fehlen Eintritts- oder Geburtsdatum bzw. das Datum des Dienstgrads – dort kann nichts berechnet werden.
        </p>
        <template v-for="group in grouped" :key="group.status">
          <h2 class="section__title">{{ group.status === 'due' ? 'Fällig' : 'Im Folgejahr' }} · {{ group.items.length }}</h2>
          <ul class="list">
            <li v-for="p in group.items" :key="`${p.member.id}-${p.rule.id}`" class="row">
              <div class="row__main">
                <span class="row__name">
                  <RouterLink :to="`/members/${p.member.id}`">{{ p.member.name }}</RouterLink>
                  <span class="muted"> · {{ p.rule.kind === 'promotion' ? `${p.member.rank || 'ohne Dienstgrad'} → ${p.rule.name}` : p.rule.name }}</span>
                </span>
                <span class="checks">
                  <span v-for="c in p.checks" :key="c.label" class="check" :class="c.ok === false ? 'check--no' : c.ok ? 'check--ok' : 'check--unknown'">
                    <i :class="c.ok === false ? 'pi pi-times' : c.ok ? 'pi pi-check' : 'pi pi-question'" :aria-label="c.ok === false ? 'fehlt' : c.ok ? 'erfüllt' : 'nicht prüfbar'"></i>
                    {{ c.label }}
                  </span>
                </span>
              </div>
              <Button
                v-if="p.status === 'due'"
                :label="p.rule.kind === 'promotion' ? 'Befördern' : 'Ehrung eintragen'"
                size="small"
                outlined
                :loading="busy === key(p)"
                @click="grant(p)"
              />
            </li>
          </ul>
        </template>
      </template>
    </section>

    <section class="card" aria-labelledby="rules-title">
      <details>
        <summary><h2 id="rules-title">Regeln ({{ rules.length }})</h2></summary>
        <p class="muted">Mit MPF abgeglichen (Parameter Ehrungen/Beförderungen): Änderungen hier gehen nach MPF und umgekehrt.</p>
        <ul class="rules">
          <li v-for="r in rules" :key="r.id">
            <button v-if="mayEditRules" type="button" class="rule-link" @click="editRule(r)">{{ r.name }}</button>
            <strong v-else>{{ r.name }}</strong>
            <span class="muted"> ({{ r.kind_display }}{{ r.person_kind !== 'PER' ? `, ${r.person_kind}` : '' }}) – {{ describeRule(r) || 'ohne Bedingungen' }}</span>
          </li>
        </ul>
        <div v-if="mayEditRules" class="rule-actions">
          <Button label="Neue Ehrung" icon="pi pi-plus" size="small" text @click="editRule(null, 'honour')" />
          <Button label="Neue Beförderung" icon="pi pi-plus" size="small" text @click="editRule(null, 'promotion')" />
        </div>
      </details>
    </section>

    <AppDialog :visible="Boolean(rule)" :header="rule?.id ? 'Regel bearbeiten' : rule?.kind === 'honour' ? 'Neue Ehrung' : 'Neue Beförderung'" :style="{ width: 'min(36rem, 96vw)' }" @update:visible="(v: boolean) => { if (!v) rule = null }">
      <form v-if="rule" class="rule-form" @submit.prevent="saveRule">
        <label class="field"><span>{{ rule.kind === 'honour' ? 'Ehrung' : 'Dienstgrad (Ziel)' }}</span><InputText v-model="rule.name" :maxlength="rule.kind === 'honour' ? 40 : 30" required /></label>
        <div class="rule-grid">
          <template v-if="rule.kind === 'honour'">
            <label class="field"><span>Dienstjahre</span><InputNumber v-model="rule.years_of_service" :min="0" input-id="r-years" /></label>
            <label class="field"><span>Zählt ab Alter</span><InputNumber v-model="rule.service_from_age" :min="0" input-id="r-from-age" /></label>
          </template>
          <template v-else>
            <label class="field"><span>Bisheriger Dienstgrad</span><InputText v-model="rule.previous_rank" maxlength="30" /></label>
            <label class="field"><span>Jahre im Dienstgrad</span><InputNumber v-model="rule.years_in_rank" :min="0" input-id="r-in-rank" /></label>
            <label class="field"><span>Mindestalter</span><InputNumber v-model="rule.min_age" :min="0" input-id="r-age" /></label>
            <label class="field"><span>Pflichtlehrgang</span><InputText v-model="rule.required_course" maxlength="40" /></label>
            <label class="field"><span>Anzahl Lehrgänge</span><InputNumber v-model="rule.course_count" :min="0" input-id="r-courses" /></label>
            <label class="field"><span>Geschlecht</span><Select v-model="rule.gender" :options="genders" option-label="label" option-value="value" /></label>
          </template>
        </div>
        <div v-if="rule.kind === 'honour'" class="conditions">
          <span class="field">Voraussetzungen und Ausnahmen</span>
          <div v-for="(c, i) in rule.conditions" :key="i" class="condition">
            <Select v-model="c.type" :options="conditionTypes" option-label="label" option-value="value" />
            <Select v-model="c.category" :options="['Ehrung', 'Einheit']" />
            <InputText v-model="c.value" maxlength="60" aria-label="Wert" />
            <Button icon="pi pi-times" text rounded severity="secondary" type="button" aria-label="Bedingung entfernen" @click="rule.conditions.splice(i, 1)" />
          </div>
          <Button label="Bedingung hinzufügen" icon="pi pi-plus" text size="small" type="button" @click="rule.conditions.push({ type: 'require', category: 'Ehrung', value: '' })" />
        </div>
        <div class="buttons">
          <Button v-if="rule.id" label="Löschen" text severity="danger" type="button" @click="removeRule" />
          <span class="spacer"></span>
          <Button label="Abbrechen" text severity="secondary" type="button" @click="rule = null" />
          <Button label="Speichern" type="submit" :loading="busy === 'rule'" />
        </div>
      </form>
    </AppDialog>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'
import Button from 'primevue/button'
import AppDialog from '@/components/common/AppDialog.vue'
import InputNumber from 'primevue/inputnumber'
import InputText from 'primevue/inputtext'
import Select from 'primevue/select'
import { useAuthStore } from '@/stores/auth'
import { useConfirm } from 'primevue/useconfirm'
import { useToast } from 'primevue/usetoast'
import StateView, { stateForError, type StateKind } from '@/components/common/StateView.vue'
import OverviewHeader from '@/components/layout/OverviewHeader.vue'
import MpfSyncedBadge from '@/components/layout/MpfSyncedBadge.vue'
import { awardsApi, describeRule, type AwardProposal, type AwardRule } from '@/api/awards'
import { classifyApiError, getApiErrorMessage } from '@/utils/apiError'

type Tab = 'all' | 'honour' | 'promotion'
const tabs: { key: Tab; label: string }[] = [
  { key: 'all', label: 'Alle' },
  { key: 'honour', label: 'Ehrungen' },
  { key: 'promotion', label: 'Beförderungen' },
]
const toast = useToast()
const confirm = useConfirm()
const year = ref(new Date().getFullYear())
const kind = ref<Tab>('all')
const items = ref<AwardProposal[]>([])
const rules = ref<AwardRule[]>([])
const state = ref<StateKind | null>('loading')
const busy = ref('')
const incomplete = ref(0)

const key = (p: AwardProposal) => `${p.member.id}-${p.rule.id}`
const count = (tab: Tab) => items.value.filter((p) => p.status === 'due' && (tab === 'all' || p.rule.kind === tab)).length
const visible = computed(() => items.value.filter((p) => kind.value === 'all' || p.rule.kind === kind.value))
const grouped = computed(() =>
  (['due', 'next_year'] as const)
    .map((status) => ({ status, items: visible.value.filter((p) => p.status === status) }))
    .filter((g) => g.items.length)
)

async function load() {
  try {
    const [proposals, ruleList] = await Promise.all([awardsApi.proposals(year.value), awardsApi.rules()])
    items.value = proposals.data.results
    incomplete.value = proposals.data.incomplete_members ?? 0
    rules.value = ruleList.data
    state.value = null
  } catch (error) {
    state.value = stateForError(classifyApiError(error))
  }
}

function grant(p: AwardProposal) {
  const today = new Date().toISOString().slice(0, 10)
  confirm.require({
    header: p.rule.kind === 'promotion' ? `${p.member.name} befördern?` : `Ehrung für ${p.member.name} eintragen?`,
    message:
      p.rule.kind === 'promotion'
        ? `Neuer Dienstgrad „${p.rule.name}“ ab heute; der bisherige Dienstgrad endet. Steht danach auch in MPF.`
        : `„${p.rule.name}“ mit heutigem Datum in den Werdegang. Steht danach auch in MPF.`,
    acceptLabel: 'Eintragen',
    rejectLabel: 'Abbrechen',
    accept: async () => {
      busy.value = key(p)
      try {
        await awardsApi.grant(p.member.id, p.rule.id, today)
        toast.add({ severity: 'success', summary: 'Eingetragen', detail: `${p.member.name}: ${p.rule.name}`, life: 3000 })
        await load()
      } catch (error) {
        toast.add({ severity: 'error', summary: 'Nicht eingetragen', detail: getApiErrorMessage(error, 'Bitte erneut versuchen.'), life: 8000 })
      } finally {
        busy.value = ''
      }
    },
  })
}

// --- Regeln pflegen ---------------------------------------------------------------------------
const auth = useAuthStore()
const mayEditRules = computed(() => auth.hasPerm('awards.change_awardrule'))
const rule = ref<AwardRule | null>(null)
const genders = [{ label: 'alle', value: '' }, { label: 'weiblich', value: 'female' }, { label: 'männlich', value: 'male' }]
const conditionTypes = [{ label: 'Voraussetzung', value: 'require' }, { label: 'Ausnahme', value: 'exclude' }]

function editRule(existing: AwardRule | null, kind: 'honour' | 'promotion' = 'honour') {
  rule.value = existing
    ? JSON.parse(JSON.stringify(existing))
    : {
        id: 0, kind, kind_display: '', name: '', person_kind: 'PER', level: '', years_of_service: null, service_from_age: null, gender: '',
        previous_rank: '', years_in_rank: null, min_age: null, required_course: '', course_count: null, other_course: '', other_course_count: null,
        position: '', conditions: [], is_active: true, from_mpf: false,
      }
}

async function saveRule() {
  if (!rule.value) return
  busy.value = 'rule'
  try {
    const { id, kind_display: _k, from_mpf: _f, ...data } = rule.value
    data.conditions = data.conditions.filter((c) => c.value.trim())
    await (id ? awardsApi.updateRule(id, data) : awardsApi.createRule(data))
    toast.add({ severity: 'success', summary: 'Regel gespeichert', detail: 'Wird auch in MPF übernommen.', life: 3000 })
    rule.value = null
    await load()
  } catch (error) {
    toast.add({ severity: 'error', summary: 'Nicht gespeichert', detail: getApiErrorMessage(error, 'Bitte Eingaben prüfen.'), life: 8000 })
  } finally {
    busy.value = ''
  }
}

async function removeRule() {
  if (!rule.value?.id) return
  await awardsApi.removeRule(rule.value.id)
  rule.value = null
  await load()
}

onMounted(load)
</script>

<style scoped>
.awards { display: grid; grid-template-columns: minmax(0, 1fr); gap: var(--jf-space-2); }
.awards :deep(.overview-header) { margin-bottom: 0; }
.awards > .card { max-width: 64rem; }
.card { display: grid; gap: var(--jf-space-1-5); padding: var(--jf-space-2); border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-lg); background: var(--jf-color-card); min-width: 0; }
.year { display: grid; gap: 4px; font-size: var(--jf-text-sm); font-weight: var(--jf-weight-semibold); width: 9rem; }
.muted { margin: 0; color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); }
.tabs { display: inline-flex; flex-wrap: wrap; border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-md); overflow: hidden; justify-self: start; }
.tab { min-height: 2.75rem; padding: 0 var(--jf-space-1-5); border: 0; background: none; color: var(--jf-color-text); font: inherit; font-size: var(--jf-text-sm); cursor: pointer; }
.tab[aria-pressed='true'] { background: var(--jf-color-selected); font-weight: var(--jf-weight-semibold); }
.tab:focus-visible { outline: var(--jf-focus-ring); outline-offset: -2px; }
.count { color: var(--jf-color-text-muted); }
.hint { margin: 0; display: flex; gap: var(--jf-space-1); align-items: baseline; padding: var(--jf-space-1) var(--jf-space-1-5); border-radius: var(--jf-radius-md); background: var(--jf-color-ground); font-size: var(--jf-text-sm); color: var(--jf-color-text-muted); }
.section__title { margin: var(--jf-space-1) 0 0; font-size: var(--jf-text-xs); font-weight: var(--jf-weight-bold); letter-spacing: 0.08em; text-transform: uppercase; color: var(--jf-color-text-muted); }
.list { list-style: none; margin: 0; padding: 0; display: grid; }
.row { display: flex; flex-wrap: wrap; gap: var(--jf-space-1); align-items: center; padding: var(--jf-space-1) 0; border-top: 1px solid var(--jf-color-border); }
.row__main { flex: 1 1 20rem; display: grid; gap: 4px; min-width: 0; }
.row__name { font-size: var(--jf-text-sm); font-weight: var(--jf-weight-semibold); }
.row__name a { color: var(--jf-color-primary); }
.checks { display: flex; flex-wrap: wrap; gap: 4px; }
.check { display: inline-flex; align-items: center; gap: 4px; padding: 2px var(--jf-space-1); border-radius: 999px; font-size: var(--jf-text-xs); background: var(--jf-color-ground); }
.check--ok { color: var(--jf-color-success); }
.check--no { color: var(--jf-color-danger); }
.check--unknown { color: var(--jf-color-text-muted); }
details summary { cursor: pointer; list-style-position: outside; }
details summary h2 { display: inline; font-size: var(--jf-text-lg); }
.rule-link { border: 0; background: none; padding: 0; color: var(--jf-color-primary); font: inherit; font-weight: var(--jf-weight-semibold); text-decoration: underline; cursor: pointer; }
.rule-actions, .buttons { display: flex; flex-wrap: wrap; gap: var(--jf-space-1); }
.spacer { flex: 1; }
.rule-form { display: grid; gap: var(--jf-space-1-5); }
.rule-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(min(11rem, 100%), 1fr)); gap: var(--jf-space-1-5); }
.field { display: grid; gap: 4px; font-size: var(--jf-text-sm); font-weight: var(--jf-weight-semibold); min-width: 0; }
.field :deep(input), .field :deep(.p-inputnumber), .field :deep(.p-select) { width: 100%; }
.conditions { display: grid; gap: var(--jf-space-1); }
.condition { display: grid; grid-template-columns: minmax(0, 9rem) minmax(0, 7rem) minmax(0, 1fr) auto; gap: var(--jf-space-1); align-items: center; }
.rules { margin: var(--jf-space-1) 0 0; padding-left: var(--jf-space-2); display: grid; gap: 4px; font-size: var(--jf-text-sm); }
</style>

<template>
  <div class="awards">
    <section class="card" aria-labelledby="awards-title">
      <div class="head">
        <div>
          <h1 id="awards-title">Ehrungen und Beförderungen</h1>
          <p class="muted">Wer im Jahr {{ year }} fällig ist – berechnet aus den Regeln in MPF. Eintragen schreibt den Werdegang (auch in MPF).</p>
        </div>
        <label class="year">
          <span>Jahr</span>
          <InputNumber v-model="year" :use-grouping="false" :min="2000" :max="2100" show-buttons input-id="awards-year" @update:model-value="load" />
        </label>
      </div>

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
        <p class="muted">Gepflegt in MPF (Parameter Ehrungen/Beförderungen) und von dort übernommen.</p>
        <ul class="rules">
          <li v-for="r in rules" :key="r.id">
            <strong>{{ r.name }}</strong> <span class="muted">({{ r.kind_display }}{{ r.person_kind !== 'PER' ? `, ${r.person_kind}` : '' }})</span>
            <span class="muted"> – {{ describeRule(r) || 'ohne Bedingungen' }}</span>
          </li>
        </ul>
      </details>
    </section>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'
import Button from 'primevue/button'
import InputNumber from 'primevue/inputnumber'
import { useConfirm } from 'primevue/useconfirm'
import { useToast } from 'primevue/usetoast'
import StateView, { stateForError, type StateKind } from '@/components/common/StateView.vue'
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
        toast.add({ severity: 'error', summary: 'Nicht eingetragen', detail: getApiErrorMessage(error, 'Bitte erneut versuchen.'), life: 5000 })
      } finally {
        busy.value = ''
      }
    },
  })
}

onMounted(load)
</script>

<style scoped>
.awards { display: grid; gap: var(--jf-space-2); max-width: 64rem; }
.card { display: grid; gap: var(--jf-space-1-5); padding: var(--jf-space-2); border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-lg); background: var(--jf-color-card); min-width: 0; }
.card h1 { margin: 0; font-size: var(--jf-text-xl); }
.head { display: flex; flex-wrap: wrap; justify-content: space-between; gap: var(--jf-space-1-5); align-items: flex-end; }
.head > div { flex: 1 1 20rem; }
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
.rules { margin: var(--jf-space-1) 0 0; padding-left: var(--jf-space-2); display: grid; gap: 4px; font-size: var(--jf-text-sm); }
</style>

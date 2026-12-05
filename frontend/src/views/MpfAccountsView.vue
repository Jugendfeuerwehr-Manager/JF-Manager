<template>
  <div class="accounts">
    <header class="accounts__head">
      <div>
        <h1>Benutzer aus MP-FEUER</h1>
        <p class="muted">
          Konten und Rechte aus MP-FEUER als Vorschlag. Wirksam wird ein Recht erst mit deiner Freigabe; wird es in
          MP-FEUER entzogen oder das Konto gesperrt, entfällt es hier sofort. Passwörter werden nie übernommen.
        </p>
      </div>
      <SegmentedControl v-if="accounts.length" v-model="filter" :options="filterOptions" label="Konten filtern" />
    </header>

    <StateView v-if="state" :kind="state" @retry="load" />
    <StateView v-else-if="!visible.length" kind="empty" title="Keine Konten" message="In dieser Ansicht gibt es nichts zu tun." />

    <ul v-else class="accounts__list" aria-label="Konten aus MP-FEUER">
      <li v-for="account in visible" :key="account.id" class="card" :class="{ 'card--open': openId === account.id }">
        <button type="button" class="card__head" :aria-expanded="openId === account.id" @click="toggle(account)">
          <span class="avatar" aria-hidden="true">{{ initials(account) }}</span>
          <span class="card__title">
            <strong>{{ displayName(account) }}</strong>
            <span class="muted">
              {{ account.username || '–' }}<template v-if="account.number"> · Nr. {{ account.number }}</template>
              <template v-if="account.user"> · JF Manager: {{ account.user.username }}</template>
            </span>
          </span>
          <span class="card__badges">
            <StatusBadge v-if="!account.is_active_source" label="In MP-FEUER gesperrt" severity="danger" />
            <StatusBadge v-else-if="account.proposal.pending" label="Freigabe nötig" severity="warning" />
            <StatusBadge v-else-if="account.approved_at" label="Freigegeben" severity="success" />
            <StatusBadge v-if="account.is_admin" label="Admin in MP-FEUER" severity="info" icon="pi pi-shield" />
          </span>
          <i class="pi" :class="openId === account.id ? 'pi-chevron-up' : 'pi-chevron-down'" aria-hidden="true"></i>
        </button>

        <div v-if="openId === account.id" class="card__body">
          <Message v-if="account.is_admin" severity="info" :closable="false">
            In MP-FEUER Administrator. Vorgeschlagen werden volle Rechte nur in den Modulen, die für dieses Konto
            freigeschaltet sind – Administrator im JF Manager wird niemand automatisch.
          </Message>

          <section v-for="dept in account.proposal.departments" :key="dept.department_id" class="dept">
            <h2>{{ dept.department }}</h2>
            <table class="rights">
              <caption class="sr-only">Rechte in {{ dept.department }}</caption>
              <tbody>
                <tr v-for="line in summarizeRights(dept.permissions)" :key="line.area">
                  <th scope="row">{{ line.area }}</th>
                  <td>
                    {{ line.level }}
                    <span v-if="line.permissions.some((p) => dept.added.includes(p))" class="new">neu</span>
                  </td>
                </tr>
              </tbody>
            </table>
            <div v-if="Object.keys(dept.equipment).length" class="equipment">
              <span class="label">Gerätegruppen</span>
              <span v-for="(level, code) in dept.equipment" :key="code" class="chip" :class="{ 'chip--new': dept.equipment_added[code] }">
                {{ groupName(String(code)) }}: {{ EQUIPMENT_LEVELS[level] }}
              </span>
            </div>
            <fieldset v-if="dept.sensitive.length" class="sensitive">
              <legend>Sensible Rechte – nur mit ausdrücklicher Bestätigung</legend>
              <label v-for="perm in dept.sensitive" :key="perm" class="check">
                <Checkbox v-model="sensitive[account.id]" :value="perm" :input-id="`s-${account.id}-${dept.department_id}-${perm}`" />
                <span>{{ SENSITIVE_LABELS[perm] ?? perm }}</span>
                <span v-if="dept.active.includes(perm)" class="muted">(aktiv)</span>
              </label>
            </fieldset>
          </section>

          <fieldset v-if="account.proposal.organization.sensitive.length" class="sensitive">
            <legend>Organisationsweit – nur mit ausdrücklicher Bestätigung</legend>
            <label v-for="perm in account.proposal.organization.sensitive" :key="perm" class="check">
              <Checkbox v-model="sensitive[account.id]" :value="perm" :input-id="`o-${account.id}-${perm}`" />
              <span>{{ SENSITIVE_LABELS[perm] ?? perm }}</span>
            </label>
          </fieldset>

          <p v-if="!account.proposal.departments.length" class="muted">
            Keine Rechte mit Entsprechung im JF Manager (oder die Abteilung ist noch nicht verknüpft).
          </p>
          <details v-if="account.proposal.unmapped.length || account.proposal.later.length" class="later">
            <summary>Ohne Entsprechung im JF Manager ({{ account.proposal.unmapped.length + account.proposal.later.length }})</summary>
            <ul>
              <li v-for="item in account.proposal.later" :key="item">{{ item }}</li>
              <li v-for="item in account.proposal.unmapped" :key="item" class="mono">{{ item }}</li>
            </ul>
          </details>

          <section v-if="account.is_active_source" class="link">
            <h2>Konto im JF Manager</h2>
            <p v-if="account.user" class="linked">
              <i class="pi pi-link" aria-hidden="true"></i>
              Verknüpft mit <strong>{{ account.user.name }}</strong> ({{ account.user.username }})
              <StatusBadge v-if="!account.user.is_active" label="noch nicht eingeladen" severity="neutral" />
            </p>
            <template v-else>
              <SegmentedControl v-model="form(account).mode" :options="modeOptions(account)" label="Konto wählen" />
              <div v-if="form(account).mode === 'create'" class="fields">
                <label>Benutzername<InputText v-model="form(account).username" autocomplete="off" /></label>
                <label>E-Mail für die Einladung<InputText v-model="form(account).email" type="email" autocomplete="off" /></label>
              </div>
              <div v-else class="fields">
                <label>Vorhandenes Konto
                  <Select v-model="form(account).linkUser" :options="account.suggestions.users" option-label="name" option-value="id" placeholder="Konto wählen" />
                </label>
              </div>
            </template>
            <label v-if="!account.member && account.suggestions.members.length" class="fields">Person (Mitglied)
              <Select v-model="form(account).member" :options="account.suggestions.members" option-label="name" option-value="id" show-clear placeholder="optional" />
            </label>
            <p v-else-if="account.member" class="muted">Person: {{ account.member.name }}</p>

            <div class="actions">
              <Button
                v-if="account.proposal.pending || !account.approved_at || sensitiveChanged(account)"
                label="Rechte freigeben"
                icon="pi pi-check"
                :loading="busy === account.id"
                :disabled="!canApprove(account)"
                @click="approve(account)"
              />
              <Button
                v-if="account.user && account.approved_at && !account.user.is_active"
                label="Einladen"
                icon="pi pi-send"
                severity="secondary"
                :loading="busy === account.id"
                :disabled="!account.user.email"
                v-tooltip.top="account.user.email ? 'Konto aktivieren und Link zum Passwort-Setzen senden' : 'Keine E-Mail-Adresse hinterlegt'"
                @click="invite(account)"
              />
              <Button
                v-if="account.approved_at"
                label="Freigabe zurückziehen"
                icon="pi pi-ban"
                severity="danger"
                text
                :loading="busy === account.id"
                @click="revoke(account)"
              />
            </div>
            <p v-if="account.approved_at" class="muted small">
              Freigegeben am {{ new Date(account.approved_at).toLocaleDateString('de-DE') }}<template v-if="account.approved_by"> von {{ account.approved_by }}</template>.
            </p>
          </section>
        </div>
      </li>
    </ul>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { useToast } from 'primevue/usetoast'
import Button from 'primevue/button'
import Checkbox from 'primevue/checkbox'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import Select from 'primevue/select'
import SegmentedControl, { type SegmentedOption } from '@/components/common/SegmentedControl.vue'
import StateView, { stateForError, type StateKind } from '@/components/common/StateView.vue'
import StatusBadge from '@/components/common/StatusBadge.vue'
import { syncAccountsApi, type ExternalAccount } from '@/api/syncAccounts'
import { classifyApiError, getApiErrorMessage } from '@/utils/apiError'
import { EQUIPMENT_LEVELS, SENSITIVE_LABELS, summarizeRights } from '@/utils/rightsSummary'

type Filter = 'todo' | 'approved' | 'locked' | 'all'
type Mode = 'create' | 'link'
interface AccountForm { mode: Mode; username: string; email: string; linkUser: number | null; member: number | null }

const toast = useToast()
const accounts = ref<ExternalAccount[]>([])
const state = ref<StateKind | null>('loading')
const filter = ref<Filter>('todo')
const openId = ref<number | null>(null)
const busy = ref<number | null>(null)
const sensitive = reactive<Record<number, string[]>>({})
const forms = reactive<Record<number, AccountForm>>({})

const GROUP_NAMES: Record<string, string> = {
  KLD: 'Schutzkleidung', GAS: 'Atemschutz', GSO: 'Sonstige Geräte', GSL: 'Schläuche', GEL: 'Elektrische Geräte', GFU: 'Funkgeräte', FZG: 'Fahrzeuge',
}
const groupName = (code: string) => GROUP_NAMES[code] ?? code

const isTodo = (a: ExternalAccount) => a.is_active_source && (a.proposal.pending || !a.approved_at)
const counts = computed(() => ({
  todo: accounts.value.filter(isTodo).length,
  approved: accounts.value.filter((a) => a.is_active_source && a.approved_at && !a.proposal.pending).length,
  locked: accounts.value.filter((a) => !a.is_active_source).length,
}))
const filterOptions = computed<SegmentedOption<Filter>[]>(() => [
  { value: 'todo', label: 'Freigabe nötig', count: counts.value.todo },
  { value: 'approved', label: 'Freigegeben', count: counts.value.approved },
  { value: 'locked', label: 'Gesperrt', count: counts.value.locked },
  { value: 'all', label: 'Alle', count: accounts.value.length },
])
const visible = computed(() =>
  accounts.value.filter((a) =>
    filter.value === 'todo' ? isTodo(a) : filter.value === 'approved' ? a.is_active_source && !!a.approved_at && !a.proposal.pending : filter.value === 'locked' ? !a.is_active_source : true
  )
)

const displayName = (a: ExternalAccount) => `${a.first_name} ${a.last_name}`.trim() || a.username || a.external_id
const initials = (a: ExternalAccount) => (displayName(a).split(/\s+/).map((p) => p[0] ?? '').join('').slice(0, 2) || '?').toUpperCase()

function activeSensitive(account: ExternalAccount) {
  return [...account.proposal.departments.flatMap((d) => d.sensitive.filter((p) => d.active.includes(p))), ...account.proposal.organization_active]
}

/** MP-FEUER often uses the user number as login ("002"); suggest "vorname.nachname" instead. */
function suggestUsername(account: ExternalAccount) {
  if (account.username && !/^\d+$/.test(account.username)) return account.username
  const plain = (s: string) =>
    s.toLowerCase().replace(/ä/g, 'ae').replace(/ö/g, 'oe').replace(/ü/g, 'ue').replace(/ß/g, 'ss').replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '')
  const name = [plain(account.first_name), plain(account.last_name)].filter(Boolean).join('.')
  return name || account.username
}

function form(account: ExternalAccount): AccountForm {
  if (!forms[account.id]) {
    const [suggested] = account.suggestions.users
    forms[account.id] = {
      mode: suggested ? 'link' : 'create',
      username: suggestUsername(account),
      email: account.email,
      linkUser: suggested?.id ?? null,
      member: account.suggestions.members[0]?.id ?? null,
    }
  }
  return forms[account.id]!
}

function modeOptions(account: ExternalAccount): SegmentedOption<Mode>[] {
  return [
    { value: 'create', label: 'Neues Konto' },
    { value: 'link', label: 'Vorhandenes verknüpfen', count: account.suggestions.users.length || null },
  ]
}

function toggle(account: ExternalAccount) {
  openId.value = openId.value === account.id ? null : account.id
  if (!sensitive[account.id]) sensitive[account.id] = activeSensitive(account)
}

function sensitiveChanged(account: ExternalAccount) {
  const now = [...(sensitive[account.id] ?? [])].sort().join()
  return now !== activeSensitive(account).sort().join()
}

function canApprove(account: ExternalAccount) {
  if (account.user) return true
  const f = form(account)
  return f.mode === 'create' ? f.username.trim().length > 0 : !!f.linkUser
}

function replace(updated: ExternalAccount) {
  accounts.value = accounts.value.map((a) => (a.id === updated.id ? updated : a))
  sensitive[updated.id] = activeSensitive(updated)
}

async function run(account: ExternalAccount, call: () => Promise<{ data: ExternalAccount }>, done: string) {
  busy.value = account.id
  try {
    replace((await call()).data)
    toast.add({ severity: 'success', summary: done, life: 3000 })
  } catch (error) {
    toast.add({ severity: 'error', summary: 'Nicht möglich', detail: getApiErrorMessage(error, 'Aktion fehlgeschlagen'), life: 6000 })
  } finally {
    busy.value = null
  }
}

function approve(account: ExternalAccount) {
  const f = form(account)
  const payload = account.user
    ? { include_sensitive: sensitive[account.id] ?? [], member: f.member }
    : f.mode === 'create'
      ? { include_sensitive: sensitive[account.id] ?? [], create_user: true, username: f.username.trim(), email: f.email.trim(), member: f.member }
      : { include_sensitive: sensitive[account.id] ?? [], link_user: f.linkUser, member: f.member }
  return run(account, () => syncAccountsApi.approve(account.id, payload), 'Rechte freigegeben')
}
const invite = (account: ExternalAccount) => run(account, () => syncAccountsApi.invite(account.id), 'Einladung gesendet')
const revoke = (account: ExternalAccount) => run(account, () => syncAccountsApi.revoke(account.id), 'Freigabe zurückgezogen')

async function load() {
  state.value = 'loading'
  try {
    accounts.value = (await syncAccountsApi.list()).data
    state.value = null
    if (!counts.value.todo) filter.value = 'all'
  } catch (error) {
    state.value = stateForError(classifyApiError(error))
  }
}

onMounted(load)
</script>

<style scoped>
.accounts { display: grid; gap: var(--jf-space-2); max-width: 60rem; }
.accounts__head { display: grid; gap: var(--jf-space-1-5); }
h1 { margin: 0; font-size: var(--jf-text-xl); }
h2 { margin: 0 0 var(--jf-space-1); font-size: var(--jf-text-md); }
.muted { margin: 0; color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); }
.small { font-size: var(--jf-text-xs); }
.mono { font-family: ui-monospace, Consolas, monospace; }
.accounts__list { list-style: none; margin: 0; padding: 0; display: grid; gap: var(--jf-space-1-5); }
.card { border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-lg); background: var(--jf-color-card); overflow: hidden; }
.card--open { box-shadow: var(--jf-shadow-sm, none); }
.card__head { width: 100%; display: flex; align-items: center; gap: var(--jf-space-1-5); padding: var(--jf-space-1-5) var(--jf-space-2); border: 0; background: transparent; color: var(--jf-color-text); font: inherit; text-align: left; cursor: pointer; flex-wrap: wrap; }
.card__head:focus-visible { outline: var(--jf-focus-ring); outline-offset: -2px; }
.avatar { flex: 0 0 auto; display: grid; place-items: center; width: 2.5rem; height: 2.5rem; border-radius: 50%; background: var(--surface-hover); font-weight: var(--jf-weight-semibold); }
.card__title { flex: 1 1 12rem; min-width: 0; display: grid; gap: 2px; }
.card__badges { display: flex; flex-wrap: wrap; gap: var(--jf-space-1); }
.card__body { display: grid; gap: var(--jf-space-2); padding: 0 var(--jf-space-2) var(--jf-space-2); border-top: 1px solid var(--jf-color-border); padding-top: var(--jf-space-2); }
.dept { display: grid; gap: var(--jf-space-1); }
.rights { width: 100%; border-collapse: collapse; font-size: var(--jf-text-sm); }
.rights th, .rights td { text-align: left; padding: 6px 8px; border-bottom: 1px solid var(--jf-color-border); }
.rights th { font-weight: var(--jf-weight-medium); width: 55%; }
.new { margin-left: var(--jf-space-1); padding: 1px 6px; border-radius: 999px; background: var(--jf-color-warning-soft, var(--surface-hover)); color: var(--jf-color-text); font-size: var(--jf-text-xs); }
.equipment { display: flex; flex-wrap: wrap; gap: var(--jf-space-1); align-items: center; }
.label { font-size: var(--jf-text-sm); color: var(--jf-color-text-muted); margin-right: var(--jf-space-1); }
.chip { padding: 2px 10px; border-radius: 999px; border: 1px solid var(--jf-color-border); font-size: var(--jf-text-sm); }
.chip--new { border-style: dashed; }
.sensitive { border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-md); padding: var(--jf-space-1) var(--jf-space-1-5); display: grid; gap: var(--jf-space-1); }
.sensitive legend { font-size: var(--jf-text-sm); font-weight: var(--jf-weight-semibold); padding: 0 4px; }
.check { display: flex; align-items: center; gap: var(--jf-space-1); font-size: var(--jf-text-sm); }
.later summary { cursor: pointer; font-size: var(--jf-text-sm); color: var(--jf-color-text-muted); }
.later ul { margin: var(--jf-space-1) 0 0; padding-left: 1.2rem; font-size: var(--jf-text-sm); }
.link { display: grid; gap: var(--jf-space-1-5); }
.linked { margin: 0; display: flex; align-items: center; gap: var(--jf-space-1); flex-wrap: wrap; }
.fields { display: flex; flex-wrap: wrap; gap: var(--jf-space-1-5); }
.fields label, label.fields { display: grid; gap: 4px; font-size: var(--jf-text-sm); flex: 1 1 14rem; min-width: 0; }
.actions { display: flex; flex-wrap: wrap; gap: var(--jf-space-1); }
.sr-only { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); }
</style>

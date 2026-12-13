<template>
  <div class="mpf">
    <OverviewHeader title="MPF-Anbindung" subtitle="Abgleich mit MPF über den Connector auf dem Server der Wehr – Einrichtung und Zustand" />

    <StateView v-if="state" :kind="state" @retry="load" />

    <section v-else-if="!jobId" class="card empty" aria-labelledby="empty-title">
      <h2 id="empty-title">Noch keine Anbindung</h2>
      <p class="muted">Lege die Anbindung an und koppele danach den Connector, der auf dem Rechner mit der MPF-Datenbank läuft.</p>
      <Button v-if="canChange" label="Anbindung anlegen" icon="pi pi-plus" :loading="busy" @click="createJob" />
      <p v-else class="muted">Zum Anlegen fehlt dir das Recht, Synchronisationen zu ändern.</p>
    </section>

    <template v-else-if="status">
      <section class="card status" :class="status.connected ? 'status--ok' : 'status--off'" aria-labelledby="status-title">
        <div class="status__main">
          <span class="status__dot" aria-hidden="true"></span>
          <div>
            <h2 id="status-title">{{ status.connected ? 'Verbunden' : status.devices.length ? 'Nicht verbunden' : 'Noch kein Connector gekoppelt' }}</h2>
            <p class="muted">{{ statusLine }}</p>
          </div>
        </div>
        <dl class="kpis">
          <div><dt>Offene Änderungen an MPF</dt><dd :class="{ warn: status.outbox.pending > 0 && !status.connected }">{{ status.outbox.pending.toLocaleString('de-DE') }}</dd><dd v-if="status.outbox.oldest_pending_at" class="muted small">älteste seit {{ formatDateTime(status.outbox.oldest_pending_at) }}</dd></div>
          <div><dt>Übertragen (24 h)</dt><dd>{{ status.outbox.sent_24h.toLocaleString('de-DE') }}</dd></div>
          <div><dt>Konten warten auf Freigabe</dt><dd>{{ status.accounts_waiting }}</dd><dd v-if="status.accounts_waiting" class="small"><RouterLink :to="{ name: 'mpf-accounts' }">Freigeben</RouterLink></dd></div>
        </dl>
        <p v-if="!status.connected && status.outbox.pending" class="muted small">Änderungen aus dem JF Manager gehen nicht verloren: Sie warten hier und werden nach dem Wiederverbinden übertragen.</p>
      </section>

      <section class="card" aria-labelledby="conflicts-title">
        <h2 id="conflicts-title">Konflikte <span v-if="status.conflicts.length" class="badge">{{ status.conflicts.length }}</span></h2>
        <p class="muted">Felder, die in MPF und im JF Manager seit dem letzten Abgleich unterschiedlich geändert wurden. Entscheide, welcher Wert gilt – der Connector schreibt ihn auf die andere Seite.</p>
        <p v-if="!status.conflicts.length" class="muted">Keine offenen Konflikte.</p>
        <div v-else class="table-wrap">
          <table class="table">
            <thead><tr><th scope="col">Datensatz</th><th scope="col">Feld</th><th scope="col">In MPF</th><th scope="col">Im JF Manager</th><th scope="col"><span class="sr-only">Entscheidung</span></th></tr></thead>
            <tbody>
              <tr v-for="c in status.conflicts" :key="c.id">
                <td><strong>{{ c.label }}</strong><br /><span class="muted small">erkannt {{ formatDateTime(c.detected_at) }}</span></td>
                <td>{{ c.field }}<br /><span class="muted small">vorher: {{ c.base || '–' }}</span></td>
                <td>{{ c.mpf || '–' }}</td>
                <td>{{ c.jfm || '–' }}</td>
                <td class="decide">
                  <template v-if="c.decision"><span class="muted small">{{ c.decision === 'mpf' ? 'MPF' : 'JF Manager' }} gewählt – wird beim nächsten Abgleich übernommen</span></template>
                  <template v-else-if="canChange">
                    <Button label="MPF" size="small" severity="secondary" outlined @click="decide(c, 'mpf')" />
                    <Button label="JF Manager" size="small" severity="secondary" outlined @click="decide(c, 'jfm')" />
                  </template>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>

      <section class="card" aria-labelledby="outage-title">
        <h2 id="outage-title">Verbindungsprotokoll</h2>
        <p class="muted">Zeiten ohne Verbindung (ab 2 Minuten, letzte 30 Tage). Änderungen gehen dabei nicht verloren: Sie warten auf beiden Seiten und werden nach dem Wiederverbinden abgeglichen.</p>
        <p v-if="!status.outages.length" class="muted">Keine Ausfälle.</p>
        <ul v-else class="outages">
          <li v-for="(o, i) in status.outages" :key="i" :class="{ ongoing: o.ongoing }">
            <strong>{{ formatDuration(o.minutes) }}</strong>
            <span>{{ formatDateTime(o.from) }} – {{ o.to ? formatDateTime(o.to) : 'jetzt' }}</span>
            <span v-if="o.reason" class="muted small">{{ o.reason }}</span>
          </li>
        </ul>
        <details v-if="status.sessions.length">
          <summary>Letzte Verbindungen</summary>
          <ul class="outages">
            <li v-for="(s, i) in status.sessions" :key="i">
              <span>{{ formatDateTime(s.connected_at) }} – {{ s.disconnected_at ? formatDateTime(s.disconnected_at) : 'besteht' }}</span>
              <span class="muted small">{{ s.device }}<template v-if="s.reason"> · {{ s.reason }}</template></span>
            </li>
          </ul>
        </details>
      </section>

      <LeadingModulesCard :job-id="jobId" />

      <section class="card" aria-labelledby="pair-title">
        <h2 id="pair-title">Connector koppeln</h2>
        <ol class="steps">
          <li>Auf dem Rechner mit der MPF-Datenbank den Connector installieren (Windows-Dienst „MpfConnector“).</li>
          <li>Dort im Startmenü <strong>„MPF-Connector einrichten“</strong> öffnen und unter <em>Verbindung</em> die Adresse dieses JF Managers und den Kopplungscode eintragen.</li>
          <li>Unter <em>Datenbank</em> Server und Datenbank wählen, Abteilungen und Felder prüfen, dann den Dienst starten.</li>
        </ol>
        <div class="pair">
          <Button v-if="canChange" :label="token ? 'Neuen Code erzeugen' : 'Kopplungscode erzeugen'" icon="pi pi-key" :loading="busy" @click="createToken" />
          <div v-if="token" class="token" role="status">
            <code class="token__code">{{ token.token }}</code>
            <Button icon="pi pi-copy" text rounded aria-label="Code kopieren" @click="copy(token.token)" />
            <span class="muted small">einmalig gültig bis {{ formatDateTime(token.expires_at) }} – wird nicht erneut angezeigt</span>
          </div>
        </div>
      </section>

      <section class="card" aria-labelledby="devices-title">
        <h2 id="devices-title">Gekoppelte Connectoren</h2>
        <p v-if="!status.devices.length" class="muted">Noch keiner.</p>
        <div v-else class="table-wrap">
          <table class="table">
            <thead>
              <tr><th scope="col">Gerät</th><th scope="col">Verbindung</th><th scope="col">Datenbank-Schema</th><th scope="col">Zertifikat</th><th scope="col"><span class="sr-only">Aktionen</span></th></tr>
            </thead>
            <tbody>
              <tr v-for="d in status.devices" :key="d.id">
                <td><strong>{{ d.name }}</strong><br /><span class="muted small">Version {{ d.connector_version || '–' }} · gekoppelt {{ formatDate(d.created_at) }}</span></td>
                <td>
                  <StatusBadge :label="d.status === 'revoked' ? 'gesperrt' : d.connected ? 'verbunden' : 'getrennt'" :severity="connectionSeverity(d)" />
                  <br /><span class="muted small">zuletzt {{ d.last_seen_at ? formatDateTime(d.last_seen_at) : 'nie' }}</span>
                </td>
                <td>
                  <StatusBadge :label="schemaLabel(d.schema_state)" :severity="schemaSeverity(d.schema_state)" />
                  <br /><span class="muted small">Version {{ d.schema_version || '–' }}</span>
                  <ul v-if="d.schema_details?.length" class="details"><li v-for="(x, i) in d.schema_details.slice(0, 3)" :key="i">{{ x }}</li></ul>
                </td>
                <td class="small">bis {{ formatDate(d.cert_not_after) }}</td>
                <td><Button v-if="canChange && d.status !== 'revoked'" label="Sperren" text severity="danger" size="small" @click="revoke(d)" /></td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>
    </template>
  </div>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import LeadingModulesCard from '@/components/mpf/LeadingModulesCard.vue'
import { RouterLink } from 'vue-router'
import Button from 'primevue/button'
import { useConfirm } from 'primevue/useconfirm'
import { useToast } from 'primevue/usetoast'
import OverviewHeader from '@/components/layout/OverviewHeader.vue'
import StateView, { stateForError, type StateKind } from '@/components/common/StateView.vue'
import StatusBadge, { type StatusSeverity } from '@/components/common/StatusBadge.vue'
import { mpfConnectionApi, type ConnectorDeviceRow, type ConnectorStatus, type SyncConflictRow } from '@/api/mpfConnection'
import { useAuthStore } from '@/stores/auth'
import { classifyApiError, getApiErrorMessage } from '@/utils/apiError'

const auth = useAuthStore()
const toast = useToast()
const confirm = useConfirm()
const canChange = computed(() => auth.hasPerm('external_sync.change_syncjob'))
const jobId = ref<number | null>(null)
const status = ref<ConnectorStatus | null>(null)
const state = ref<StateKind | null>('loading')
const busy = ref(false)
const token = ref<{ token: string; expires_at: string } | null>(null)

const formatDate = (v: string) => new Date(v).toLocaleDateString('de-DE')
const formatDateTime = (v: string) => new Date(v).toLocaleString('de-DE', { dateStyle: 'short', timeStyle: 'short' })
const SCHEMA: Record<string, [string, StatusSeverity]> = {
  ok: ['in Ordnung', 'success'],
  warning: ['Abweichung (Hinweis)', 'warning'],
  write_stopped: ['Schreiben angehalten', 'danger'],
  incompatible: ['inkompatibel – angehalten', 'danger'],
  paused: ['pausiert (MPF-Update)', 'warning'],
}
const schemaLabel = (s: string) => SCHEMA[s]?.[0] ?? (s || 'unbekannt')
const schemaSeverity = (s: string): StatusSeverity => SCHEMA[s]?.[1] ?? 'neutral'
const connectionSeverity = (d: ConnectorDeviceRow): StatusSeverity => (d.status === 'revoked' ? 'neutral' : d.connected ? 'success' : 'warning')

const statusLine = computed(() => {
  const s = status.value
  if (!s) return ''
  const active = s.devices.find((d) => d.status === 'active')
  if (!active) return 'Koppele einen Connector, damit der Abgleich startet.'
  if (s.connected) return `${active.name} · letzter Kontakt ${active.last_seen_at ? formatDateTime(active.last_seen_at) : '–'}`
  return active.last_seen_at ? `Letzter Kontakt ${formatDateTime(active.last_seen_at)} (${active.name})` : `${active.name} hat sich noch nie verbunden.`
})

async function load() {
  try {
    const job = await mpfConnectionApi.job()
    jobId.value = job?.id ?? null
    status.value = job ? (await mpfConnectionApi.status(job.id)).data : null
    state.value = null
  } catch (error) {
    state.value = stateForError(classifyApiError(error))
  }
}

async function createJob() {
  busy.value = true
  try {
    await mpfConnectionApi.create('MPF')
    await load()
  } catch (error) {
    toast.add({ severity: 'error', summary: 'Nicht angelegt', detail: getApiErrorMessage(error, 'Bitte erneut versuchen.'), life: 5000 })
  } finally {
    busy.value = false
  }
}

function formatDuration(minutes: number) {
  if (minutes < 60) return `${minutes} min`
  if (minutes < 60 * 48) return `${Math.floor(minutes / 60)} h ${minutes % 60} min`
  return `${Math.round(minutes / 60 / 24)} Tage`
}

async function decide(conflict: SyncConflictRow, take: 'mpf' | 'jfm') {
  if (!jobId.value) return
  try {
    const { data } = await mpfConnectionApi.decide(jobId.value, conflict.id, take)
    Object.assign(conflict, data)
  } catch (error) {
    toast.add({ severity: 'error', summary: 'Nicht gespeichert', detail: getApiErrorMessage(error, 'Bitte erneut versuchen.'), life: 5000 })
  }
}

async function createToken() {
  if (!jobId.value) return
  busy.value = true
  try {
    token.value = (await mpfConnectionApi.token(jobId.value)).data
  } catch (error) {
    toast.add({ severity: 'error', summary: 'Kein Code erzeugt', detail: getApiErrorMessage(error, 'Bitte erneut versuchen.'), life: 5000 })
  } finally {
    busy.value = false
  }
}

async function copy(text: string) {
  try {
    await navigator.clipboard.writeText(text)
    toast.add({ severity: 'success', summary: 'Code kopiert', life: 2000 })
  } catch {
    toast.add({ severity: 'warn', summary: 'Bitte den Code markieren und kopieren', life: 3000 })
  }
}

function revoke(device: ConnectorDeviceRow) {
  confirm.require({
    header: `„${device.name}“ sperren?`,
    message: 'Der Connector wird sofort getrennt und kann sich nicht mehr verbinden. Zum Weitermachen muss er neu gekoppelt werden.',
    acceptLabel: 'Sperren',
    rejectLabel: 'Abbrechen',
    acceptClass: 'p-button-danger',
    accept: async () => {
      try {
        await mpfConnectionApi.revoke(jobId.value!, device.id)
        await load()
      } catch (error) {
        toast.add({ severity: 'error', summary: 'Nicht gesperrt', detail: getApiErrorMessage(error, 'Bitte erneut versuchen.'), life: 5000 })
      }
    },
  })
}

let timer: ReturnType<typeof setInterval> | undefined
onMounted(() => {
  void load()
  timer = setInterval(() => { if (jobId.value) void load() }, 15000)
})
onBeforeUnmount(() => clearInterval(timer))
</script>

<style scoped>
.mpf { display: grid; grid-template-columns: minmax(0, 1fr); gap: var(--jf-space-2); max-width: 72rem; }
.card { display: grid; grid-template-columns: minmax(0, 1fr); gap: var(--jf-space-1-5); padding: var(--jf-space-2); border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-lg); background: var(--jf-color-card); min-width: 0; }
.card h2 { margin: 0; font-size: var(--jf-text-lg); }
.muted { margin: 0; color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); }
.small { font-size: var(--jf-text-xs); }
.empty { justify-items: start; }
.status__main { display: flex; align-items: center; gap: var(--jf-space-1-5); }
.status__dot { width: 14px; height: 14px; border-radius: 50%; flex: none; }
.status--ok .status__dot { background: var(--jf-color-success); }
.status--off .status__dot { background: var(--jf-color-warning); }
.kpis { margin: 0; display: grid; grid-template-columns: repeat(auto-fit, minmax(12rem, 1fr)); gap: var(--jf-space-1-5); }
.kpis > div { padding: var(--jf-space-1-5); border-radius: var(--jf-radius-md); background: var(--jf-color-ground); }
.kpis dt { font-size: var(--jf-text-xs); font-weight: var(--jf-weight-bold); letter-spacing: 0.04em; text-transform: uppercase; color: var(--jf-color-text-muted); }
.kpis dd { margin: 2px 0 0; font-size: var(--jf-text-xl, 1.5rem); font-weight: var(--jf-weight-bold); }
.kpis dd.muted, .kpis dd.small { font-size: var(--jf-text-xs); font-weight: var(--jf-weight-regular, 400); }
.kpis dd.warn { color: var(--jf-color-warning); }
.steps { margin: 0; padding-left: 1.25rem; display: grid; gap: var(--jf-space-1); font-size: var(--jf-text-sm); line-height: 1.5; }
.pair { display: flex; flex-wrap: wrap; align-items: center; gap: var(--jf-space-1-5); }
.token { display: flex; flex-wrap: wrap; align-items: center; gap: var(--jf-space-1); }
.token__code { padding: var(--jf-space-1) var(--jf-space-1-5); border-radius: var(--jf-radius-md); background: var(--jf-color-ground); font-family: ui-monospace, Consolas, monospace; font-size: var(--jf-text-lg); letter-spacing: 0.05em; user-select: all; overflow-wrap: anywhere; }
.table-wrap { position: relative; overflow-x: auto; }
.table { width: 100%; min-width: 640px; border-collapse: collapse; font-size: var(--jf-text-sm); }
.table th { text-align: left; padding: var(--jf-space-1); font-size: var(--jf-text-xs); text-transform: uppercase; letter-spacing: 0.04em; color: var(--jf-color-text-muted); border-bottom: 1px solid var(--jf-color-border); }
.table td { padding: var(--jf-space-1); border-bottom: 1px solid var(--jf-color-border); vertical-align: top; }
.badge { display: inline-block; min-width: 1.5rem; padding: 0 6px; border-radius: 999px; background: var(--jf-color-warning-surface); color: var(--jf-color-warning); font-size: var(--jf-text-xs); text-align: center; vertical-align: middle; }
.decide { white-space: nowrap; }
.decide :deep(.p-button) { margin-right: var(--jf-space-0-5); }
.outages { list-style: none; margin: 0; padding: 0; display: grid; gap: 2px; }
.outages li { display: flex; flex-wrap: wrap; gap: var(--jf-space-1); align-items: baseline; padding: var(--jf-space-1) 0; border-top: 1px solid var(--jf-color-border); font-size: var(--jf-text-sm); }
.outages li.ongoing strong { color: var(--jf-color-warning); }
details summary { cursor: pointer; min-height: 2.5rem; display: flex; align-items: center; font-size: var(--jf-text-sm); }
.details { margin: 4px 0 0; padding-left: 1rem; font-size: var(--jf-text-xs); color: var(--jf-color-text-muted); }
.sr-only { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); }
</style>

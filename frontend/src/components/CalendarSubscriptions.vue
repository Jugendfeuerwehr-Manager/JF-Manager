<script setup lang="ts">
/** Calendar subscriptions of the own account; the address is a secret and shown once (CAL-01, issue #57). */
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import Button from 'primevue/button'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import { useConfirm } from 'primevue/useconfirm'
import { useCalendarSubscriptionsStore } from '@/stores/calendarSubscriptions'
import type { CalendarSubscription } from '@/types/duties'

/** `embedded`: inside a dialog that already carries the heading. */
withDefaults(defineProps<{ embedded?: boolean }>(), { embedded: false })

const store = useCalendarSubscriptionsStore()
const confirm = useConfirm()
const name = ref('')
/** Only in this component, never in a store or in the browser storage; gone when the page is left. */
const secretUrl = ref<string | null>(null)
const copied = ref(false)
const notice = ref('')

const overview = computed(() => store.overview)
const full = computed(() => !!overview.value && overview.value.subscriptions.length >= overview.value.max)
const appUrl = computed(() => secretUrl.value?.replace(/^https?:/, 'webcal:') ?? null)
const dateFormat = new Intl.DateTimeFormat('de-DE', { dateStyle: 'medium', timeStyle: 'short' })

onMounted(() => { void store.fetchOverview() })
onBeforeUnmount(() => { secretUrl.value = null })

async function create() {
  if (!name.value.trim()) return
  notice.value = ''
  copied.value = false
  const created = await store.create(name.value.trim())
  if (!created) return
  secretUrl.value = created.url
  name.value = ''
}

async function copy() {
  if (!secretUrl.value) return
  try {
    await navigator.clipboard.writeText(secretUrl.value)
    copied.value = true
  } catch {
    notice.value = 'Kopieren ist hier nicht möglich. Markiere die Adresse und kopiere sie von Hand.'
  }
}

function askRevoke(subscription: CalendarSubscription) {
  confirm.require({
    header: 'Kalender-Abo widerrufen',
    message: `„${subscription.name}“ widerrufen? Die Adresse funktioniert danach nicht mehr. Bereits geladene Termine entfernst du in der Kalender-App.`,
    acceptLabel: 'Widerrufen',
    rejectLabel: 'Abbrechen',
    rejectProps: { severity: 'secondary', outlined: true },
    acceptProps: { severity: 'danger' },
    accept: async () => {
      if (!await store.revoke(subscription.id)) return
      secretUrl.value = null
      notice.value = 'Das Kalender-Abo wurde widerrufen.'
    },
  })
}
</script>

<template>
  <section class="calendar-abo" :class="{ 'calendar-abo--embedded': embedded }" :aria-labelledby="embedded ? undefined : 'calendar-abo-heading'">
    <h3 v-if="!embedded" id="calendar-abo-heading"><i class="pi pi-calendar" aria-hidden="true" /> Kalender-Abo</h3>
    <p class="hint">
      Zeigt deine Dienste in deiner Kalender-App, mit (+) für zugesagt, (-) für abgesagt und (?) für offen.
      Wie schnell Änderungen erscheinen, bestimmt die App; das kann einige Stunden dauern.
    </p>
    <p v-if="store.loading && !overview" class="hint" role="status">Wird geladen…</p>
    <template v-else-if="overview">
      <Message v-if="!overview.enabled" severity="info" :closable="false">Kalender-Abos sind für diese Organisation ausgeschaltet.</Message>

      <div v-if="secretUrl" class="secret" role="group" aria-labelledby="calendar-secret-title">
        <h4 id="calendar-secret-title">Deine Adresse – sie wird nur jetzt angezeigt</h4>
        <p class="hint">
          <strong>Behandle sie wie ein Passwort.</strong> Wer sie kennt, sieht deine Diensttermine, ganz ohne Anmeldung.
          Bei einem Online-Kalender wie Google oder Outlook liegt sie auch beim Anbieter.
        </p>
        <InputText :value="secretUrl" readonly aria-label="Adresse des Kalender-Abos" class="secret__url" autocomplete="off" spellcheck="false" @focus="($event.target as HTMLInputElement).select()" />
        <div class="row">
          <Button :label="copied ? 'Kopiert' : 'Adresse kopieren'" :icon="copied ? 'pi pi-check' : 'pi pi-copy'" @click="copy" />
          <a v-if="appUrl" :href="appUrl" class="open-app" rel="noreferrer"><i class="pi pi-external-link" aria-hidden="true"></i>In Kalender-App öffnen</a>
          <Button label="Fertig" severity="secondary" text @click="secretUrl = null" />
        </div>
      </div>

      <form v-if="overview.enabled && !secretUrl" class="row" @submit.prevent="create">
        <label for="calendar-name" class="name-label">Name, z. B. „Mein Handy“</label>
        <InputText id="calendar-name" v-model="name" maxlength="60" :disabled="full || store.saving" class="name" />
        <Button type="submit" label="Abo anlegen" icon="pi pi-plus" :loading="store.saving" :disabled="full || !name.trim()" />
      </form>
      <p v-if="overview.enabled && full" class="hint">Mehr als {{ overview.max }} Abos sind nicht möglich. Widerrufe zuerst eines, das du nicht mehr brauchst.</p>

      <ul v-if="overview.subscriptions.length" class="list">
        <li v-for="subscription in overview.subscriptions" :key="subscription.id">
          <div class="info">
            <strong>{{ subscription.name }}</strong>
            <span class="hint">
              Angelegt {{ dateFormat.format(new Date(subscription.created_at)) }} ·
              {{ subscription.last_used_at ? `zuletzt abgerufen ${dateFormat.format(new Date(subscription.last_used_at))}` : 'noch nie abgerufen' }}
            </span>
          </div>
          <Button label="Widerrufen" icon="pi pi-trash" severity="secondary" outlined :disabled="store.saving" :aria-label="`Kalender-Abo ${subscription.name} widerrufen`" @click="askRevoke(subscription)" />
        </li>
      </ul>
      <p v-if="overview.subscriptions.length" class="hint">
        Ein Abo, das {{ overview.unused_days }} Tage nicht abgerufen wird, läuft ab. Eine Passwortänderung beendet Abos nicht; widerrufe sie hier, zum Beispiel wenn ein Gerät verloren geht.
      </p>
    </template>
    <Message v-if="store.error" severity="error" role="alert">{{ store.error }}</Message>
    <Message v-if="notice" severity="info" role="status">{{ notice }}</Message>
  </section>
</template>

<style scoped>
.calendar-abo { display: flex; flex-direction: column; gap: 1rem; margin-bottom: 2rem; }
.calendar-abo--embedded { margin-bottom: 0; }
h3 { display: flex; align-items: center; gap: .5rem; margin: 0; }
h4 { margin: 0; font-size: 1rem; }
.hint { margin: 0; color: var(--text-color-secondary); font-size: .9rem; }
.row { display: flex; flex-wrap: wrap; align-items: center; gap: .5rem .75rem; }
.name-label { flex-basis: 100%; font-weight: 600; }
.name { flex: 1 1 14rem; max-width: 24rem; min-height: var(--jf-touch-target); }
.secret { display: flex; flex-direction: column; gap: .75rem; padding: 1rem; border: 1px solid var(--jf-color-primary); border-radius: var(--jf-radius-md); }
.secret__url { width: 100%; font-family: monospace; font-size: .85rem; }
.open-app { display: inline-flex; align-items: center; gap: .5rem; min-height: var(--jf-touch-target); color: var(--jf-color-primary); font-weight: 600; text-decoration: none; }
.list { display: flex; flex-direction: column; margin: 0; padding: 0; list-style: none; }
.list li { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: .75rem; padding: .75rem 0; border-top: 1px solid var(--jf-color-border); }
.info { display: flex; flex-direction: column; gap: .15rem; min-width: 0; overflow-wrap: anywhere; }
</style>

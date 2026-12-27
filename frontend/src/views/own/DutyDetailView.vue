<template>
  <AppPage class="duty-detail">
    <OverviewHeader
      :title="duty?.title ?? 'Dienst'"
      :eyebrow="duty ? `${dutyWhen(duty)}` : undefined"
      :subtitle="duty ? [duty.place, duty.department?.name].filter(Boolean).join(' · ') || undefined : undefined"
      back-to="/ich/dienste"
      back-label="Meine Dienste"
    />
    <StateView v-if="store.currentLoading && !duty" kind="loading" title="Dienst wird geladen …" />
    <StateView
      v-else-if="store.currentError === 'not_found'"
      kind="empty"
      title="Dienst nicht gefunden"
      message="Vielleicht wurde er gelöscht, oder deine Rückmeldung ist nicht mehr gefragt."
    />
    <StateView v-else-if="store.currentError" :kind="stateForError(store.currentError)" title="Dienst konnte nicht geladen werden" @retry="store.fetchDuty(id)" />

    <template v-else-if="duty">
      <RestrictedBadge v-if="duty.restricted" class="duty-detail__restricted" />
      <section class="answer" aria-label="Deine Rückmeldung">
        <p class="banner" :class="`banner--${banner.tone}`" role="status"><i :class="banner.icon" aria-hidden="true"></i>{{ banner.text }}</p>
        <div v-if="duty.may_answer" class="answer__buttons">
          <Button
            :label="duty.state === 'yes' ? 'Zugesagt' : 'Zusagen'" icon="pi pi-check" :aria-pressed="duty.state === 'yes'"
            :severity="duty.state === 'yes' ? 'success' : duty.state === 'no' ? 'secondary' : undefined"
            :outlined="duty.state === 'no'" :loading="store.saving && !declining" :disabled="store.saving" @click="accept"
          />
          <Button
            :label="duty.state === 'no' ? 'Abgesagt' : 'Absagen'" icon="pi pi-times" :aria-pressed="duty.state === 'no'"
            :severity="duty.state === 'no' ? 'danger' : 'secondary'" :outlined="duty.state !== 'no'" :disabled="store.saving" @click="openDecline"
          />
        </div>
        <p v-if="message" class="error" role="alert"><i class="pi pi-exclamation-circle" aria-hidden="true"></i>{{ message }}</p>
        <p class="muted">{{ deadline }}</p>
      </section>

      <section class="card" aria-labelledby="duty-people">
        <h2 id="duty-people">{{ configuration.staff_label }}</h2>
        <p class="counts">{{ countsText(duty.counts) }}</p>
        <ul v-if="duty.people?.length" class="people">
          <li v-for="person in duty.people" :key="person.id"><span>{{ person.name }}</span><StatusBadge v-bind="dutyStateMeta(person.state)" /></li>
        </ul>
      </section>

      <section v-if="duty.public_note || duty.description" class="card" aria-labelledby="duty-note">
        <h2 id="duty-note">Hinweis zum Dienst</h2>
        <p v-if="duty.public_note" class="text">{{ duty.public_note }}</p>
        <p v-if="duty.description" class="text">{{ duty.description }}</p>
      </section>

      <nav v-if="links.length" class="links" aria-label="Weitere Ansichten">
        <router-link v-for="link in links" :key="link.to" :to="link.to"><i :class="link.icon" aria-hidden="true"></i>{{ link.label }}</router-link>
      </nav>

      <DutyDeclineSheet v-if="declining" :duty="duty" :busy="store.saving" :error="sheetError" @close="declining = false" @submit="decline" />
    </template>
  </AppPage>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import Button from 'primevue/button'
import type { ReasonCategory } from '@/api/participation'
import RestrictedBadge from '@/components/common/RestrictedBadge.vue'
import StateView, { stateForError } from '@/components/common/StateView.vue'
import StatusBadge from '@/components/common/StatusBadge.vue'
import DutyDeclineSheet from '@/components/duties/DutyDeclineSheet.vue'
import AppPage from '@/components/layout/AppPage.vue'
import OverviewHeader from '@/components/layout/OverviewHeader.vue'
import { useAuthStore } from '@/stores/auth'
import { useDutiesStore } from '@/stores/duties'
import { countsText, dutyReasonLabel, dutyStateMeta, dutyWhen } from '@/utils/duties'
import { formatDeadline } from '@/utils/portalSessions'
import { useClientConfiguration } from '@/composables/useClientConfiguration'

const { configuration } = useClientConfiguration()

const props = defineProps<{ id: number }>()
const store = useDutiesStore()
const auth = useAuthStore()
const duty = computed(() => store.current)

const message = ref<string | null>(null)
const sheetError = ref<string | null>(null)
const declining = ref(false)

watch(() => props.id, (id) => {
  message.value = null
  declining.value = false
  void store.fetchDuty(id)
}, { immediate: true })

const banner = computed(() => {
  const current = duty.value
  if (!current) return { text: '', tone: 'open', icon: '' }
  if (current.session_status === 'cancelled') return { text: 'Dieser Dienst wurde abgesagt.', tone: 'no', icon: 'pi pi-ban' }
  if (current.state === 'yes') return { text: 'Du hast zugesagt.', tone: 'yes', icon: 'pi pi-check-circle' }
  if (current.state === 'no') {
    const reason = dutyReasonLabel(current.reason_category)
    return { text: reason ? `Du hast abgesagt (${reason}).` : 'Du hast abgesagt.', tone: 'no', icon: 'pi pi-times-circle' }
  }
  return { text: current.may_answer ? 'Deine Rückmeldung fehlt noch.' : 'Du hast keine Rückmeldung gegeben.', tone: 'open', icon: 'pi pi-question-circle' }
})

const deadline = computed(() => {
  const current = duty.value
  if (!current) return ''
  if (!current.may_answer) return 'Rückmeldungen sind nicht mehr möglich.'
  const until = `${formatDeadline(current.closes_at)} Uhr`
  return current.overdue
    ? `Die Frist endete ${until}. Du kannst bis Dienstbeginn trotzdem antworten.`
    : `Rückmeldung bis ${until}. Ändern geht bis Dienstbeginn.`
})

const links = computed(() => {
  const current = duty.value
  if (!current) return []
  const list: Array<{ to: string, label: string, icon: string }> = []
  if (current.may_open_plan) list.push({ to: `/training/sessions/${current.id}/plan`, label: 'Übungsplan öffnen', icon: 'pi pi-calendar' })
  if (current.service_id && auth.hasPerm('servicebook.view_service')) list.push({ to: `/servicebook/${current.service_id}`, label: 'Dienst im Dienstbuch', icon: 'pi pi-book' })
  return list
})

async function accept() {
  if (!duty.value || duty.value.state === 'yes') return
  message.value = null
  const result = await store.respond(duty.value, 'yes')
  if (!result.ok) message.value = result.message ?? null
}

function openDecline() {
  message.value = null
  sheetError.value = null
  declining.value = true
}

async function decline(reason: { category: ReasonCategory, note: string }) {
  if (!duty.value) return
  sheetError.value = null
  const result = await store.respond(duty.value, 'no', reason)
  if (result.ok) {
    declining.value = false
    return
  }
  sheetError.value = result.message ?? null
}
</script>

<style scoped>
.duty-detail__restricted { align-self: flex-start; }
.answer, .card { display: flex; flex-direction: column; gap: var(--jf-space-1-5); padding: var(--jf-space-2); border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-lg); background: var(--jf-color-card); }
.banner { display: flex; align-items: center; gap: var(--jf-space-1); margin: 0; padding: var(--jf-space-1-5); border-radius: var(--jf-radius-md); font-weight: var(--jf-weight-semibold); }
.banner--yes { background: var(--p-green-100); color: var(--p-green-800); }
.banner--no { background: var(--p-red-100); color: var(--p-red-800); }
.banner--open { background: var(--p-amber-100); color: var(--p-amber-900); }
.app-dark .banner--yes { background: color-mix(in srgb, var(--p-green-400), transparent 84%); color: var(--p-green-300); }
.app-dark .banner--no { background: color-mix(in srgb, var(--p-red-400), transparent 84%); color: var(--p-red-300); }
.app-dark .banner--open { background: color-mix(in srgb, var(--p-amber-400), transparent 84%); color: var(--p-amber-300); }
.answer__buttons { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: var(--jf-space-1); max-width: 30rem; }
.answer__buttons :deep(.p-button) { min-height: 48px; }
h2 { margin: 0; font-size: var(--jf-text-md); font-weight: var(--jf-weight-semibold); }
.muted { margin: 0; color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); }
.error { margin: 0; color: var(--p-red-700); font-size: var(--jf-text-sm); }
.error i { margin-right: var(--jf-space-0-5); }
.app-dark .error { color: var(--p-red-300); }
.counts { margin: 0; font-weight: var(--jf-weight-semibold); }
.people { display: flex; flex-direction: column; margin: 0; padding: 0; list-style: none; }
.people li { display: flex; align-items: center; justify-content: space-between; gap: var(--jf-space-1); padding: var(--jf-space-1) 0; border-top: 1px solid var(--jf-color-border); }
.text { margin: 0; white-space: pre-line; overflow-wrap: anywhere; }
.links { display: flex; flex-wrap: wrap; gap: var(--jf-space-1) var(--jf-space-3); }
.links a { display: inline-flex; align-items: center; gap: var(--jf-space-1); min-height: var(--jf-touch-target); color: var(--jf-color-primary); font-weight: var(--jf-weight-semibold); text-decoration: none; }
.links a:focus-visible { outline: var(--jf-focus-ring); outline-offset: 2px; }
</style>

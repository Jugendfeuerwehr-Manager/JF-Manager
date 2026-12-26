<template>
  <div class="person-account">
    <SettingsCard title="Zugang">
      <div>
        <SettingsRow label="Konto" field-id="account-state" :help-text="user.is_active ? 'Die Person kann sich anmelden.' : 'Gesperrt. Rollen bleiben erhalten, bis das Konto wieder aktiv ist.'">
          <Button
            v-if="mayChange"
            id="account-state"
            :label="user.is_active ? 'Sperren' : 'Aktivieren'"
            :icon="user.is_active ? 'pi pi-ban' : 'pi pi-check-circle'"
            severity="secondary"
            outlined
            :disabled="isSelf"
            @click="user.is_active ? confirmDeactivate() : setActive(true)"
          />
        </SettingsRow>
        <SettingsRow v-if="auth.user?.is_superuser && user.mfa" label="Zwei-Faktor-Anmeldung" field-id="account-mfa">
          <template #help>
            {{ mfaSummary }}
            <template v-if="user.mfa.reset_blocker === 'console_only'"> Administrationskonto: Zurücksetzen nur auf dem Server mit <code>jfctl admin reset-mfa --user {{ user.username }}</code>.</template>
            <template v-else-if="user.mfa.reset_blocker === 'self'"> Die eigene verwaltest du im Profil.</template>
          </template>
          <Button v-if="user.mfa.enabled && user.mfa.ui_reset_allowed" id="account-mfa" label="Zurücksetzen" icon="pi pi-refresh" severity="secondary" outlined @click="confirmResetMfa" />
        </SettingsRow>
      </div>
    </SettingsCard>

    <UserDetailForm :user="user" @saved="emit('changed')" />

    <SettingsCard v-if="auth.user?.is_superuser && !isSelf" title="Konto entfernen" description="Löscht das Konto oder anonymisiert es, wenn Verläufe daran hängen. Du siehst vorher, was passiert.">
      <Button label="Konto entfernen" icon="pi pi-trash" severity="danger" outlined class="remove" :loading="removing" @click="confirmRemove" />
    </SettingsCard>
  </div>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import Button from 'primevue/button'
import { useConfirm } from 'primevue/useconfirm'
import { useToast } from 'primevue/usetoast'
import UserDetailForm from '@/components/admin/molecules/UserDetailForm.vue'
import SettingsRow from '@/components/settings/atoms/SettingsRow.vue'
import SettingsCard from '@/components/settings/molecules/SettingsCard.vue'
import { useAdminStore } from '@/stores/admin'
import { useAuthStore } from '@/stores/auth'
import type { AccountRemovalPlan, AdminUserDetail } from '@/types/admin'
import { accountRemovalMessage } from '@/utils/accountRemoval'
import { getApiErrorMessage } from '@/utils/apiError'

/** Sign-in, second factor and personal data of an account. */
const props = defineProps<{ user: AdminUserDetail }>()
const emit = defineEmits<{ changed: []; removed: [] }>()

const admin = useAdminStore()
const auth = useAuthStore()
const confirm = useConfirm()
const toast = useToast()

const isSelf = computed(() => auth.user?.id === props.user.id)
const mayChange = computed(() => auth.hasPerm('users.change_customuser'))
const personName = computed(() => props.user.full_name || props.user.username)

const mfaSummary = computed(() => {
  const mfa = props.user.mfa
  if (!mfa?.enabled) return 'Nicht eingerichtet.'
  const parts = []
  if (mfa.totp) parts.push('Authenticator-App')
  if (mfa.passkeys) parts.push(mfa.passkeys === 1 ? '1 Passkey' : `${mfa.passkeys} Passkeys`)
  return `Aktiv: ${parts.join(', ')}.`
})

function fail(summary: string, error: unknown) {
  toast.add({ severity: 'error', summary, detail: getApiErrorMessage(error, 'Bitte erneut versuchen.'), life: 6000 })
}

async function setActive(active: boolean) {
  try {
    await admin.updateUser(props.user.id, { is_active: active })
    toast.add({ severity: 'success', summary: active ? 'Konto aktiviert' : 'Konto gesperrt', life: 3000 })
    emit('changed')
  } catch (error) {
    fail(active ? 'Aktivieren fehlgeschlagen' : 'Sperren fehlgeschlagen', error)
  }
}

function confirmDeactivate() {
  confirm.require({
    header: 'Konto sperren?',
    message: `${personName.value} kann sich danach nicht mehr anmelden. Du kannst das Konto jederzeit wieder aktivieren.`,
    icon: 'pi pi-ban',
    rejectLabel: 'Abbrechen',
    acceptLabel: 'Sperren',
    acceptProps: { severity: 'warn' },
    accept: () => setActive(false),
  })
}

function confirmResetMfa() {
  confirm.require({
    header: 'Zwei-Faktor-Anmeldung zurücksetzen?',
    message: `Authenticator-App, Passkeys und Wiederherstellungscodes von ${personName.value} werden entfernt und alle Sitzungen des Kontos beendet. Vorher die Identität der Person prüfen.`,
    icon: 'pi pi-shield',
    rejectLabel: 'Abbrechen',
    acceptLabel: 'Zurücksetzen',
    acceptProps: { severity: 'warn' },
    accept: async () => {
      try {
        await admin.resetUserMfa(props.user.id)
        toast.add({ severity: 'success', summary: 'Zwei-Faktor-Anmeldung zurückgesetzt', detail: `${personName.value} richtet sie bei der nächsten Anmeldung neu ein.`, life: 5000 })
        emit('changed')
      } catch (error) {
        fail('Zurücksetzen fehlgeschlagen', error)
      }
    },
  })
}

const removing = ref(false)

/** Superuser only: delete an unused account or anonymize it at once (#46). */
async function confirmRemove() {
  removing.value = true
  let plan: AccountRemovalPlan
  try {
    plan = await admin.fetchRemovalPlan(props.user.id)
  } catch (error) {
    fail('Prüfung fehlgeschlagen', error)
    return
  } finally {
    removing.value = false
  }
  if (plan.blocker) {
    toast.add({ severity: 'warn', summary: 'Entfernen nicht möglich', detail: plan.detail ?? undefined, life: 6000 })
    return
  }
  const anonymize = plan.mode === 'anonymize'
  confirm.require({
    header: anonymize ? 'Konto anonymisieren?' : 'Konto löschen?',
    message: accountRemovalMessage(plan, props.user.username),
    icon: 'pi pi-trash',
    rejectLabel: 'Abbrechen',
    acceptLabel: anonymize ? 'Anonymisieren' : 'Endgültig löschen',
    acceptProps: { severity: 'danger' },
    accept: remove,
  })
}

async function remove() {
  removing.value = true
  try {
    const result = await admin.removeUser(props.user.id)
    toast.add({ severity: 'success', summary: result === 'deleted' ? 'Konto gelöscht' : 'Konto anonymisiert', life: 4000 })
    emit('removed')
  } catch (error) {
    fail('Entfernen fehlgeschlagen', error)
  } finally {
    removing.value = false
  }
}
</script>

<style scoped>
.person-account { display: flex; flex-direction: column; gap: var(--jf-space-2); width: 100%; max-width: 48rem; }
.remove { align-self: flex-start; min-height: var(--jf-touch-target); }
.person-account :deep(.settings-row__control > .p-button) { align-self: flex-end; min-height: var(--jf-touch-target); }
code { font-family: var(--jf-font-mono); overflow-wrap: anywhere; }
@media (max-width: 600px) { .person-account :deep(.settings-row__control > .p-button) { align-self: flex-start; } }
</style>

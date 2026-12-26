<template>
  <form ref="form" class="account-form" @submit.prevent="handleSubmit">
    <Message v-if="errorMessage" severity="error" :closable="false"><span class="error-lines">{{ errorMessage }}</span></Message>

    <SettingsCard title="Person">
      <div>
        <SettingsRow label="Vorname" field-id="first_name"><InputText id="first_name" v-model="localData.first_name" :disabled="locked" fluid /></SettingsRow>
        <SettingsRow label="Nachname" field-id="last_name"><InputText id="last_name" v-model="localData.last_name" :disabled="locked" fluid /></SettingsRow>
        <SettingsRow label="E-Mail" field-id="email"><InputText id="email" v-model="localData.email" type="email" :disabled="locked" fluid /></SettingsRow>
        <SettingsRow label="Telefon" field-id="phone"><InputText id="phone" v-model="localData.phone" type="tel" :disabled="locked" fluid /></SettingsRow>
        <SettingsRow label="Mobil" field-id="mobile_phone"><InputText id="mobile_phone" v-model="localData.mobile_phone" type="tel" :disabled="locked" fluid /></SettingsRow>
        <SettingsRow label="Straße" field-id="street"><InputText id="street" v-model="localData.street" :disabled="locked" fluid /></SettingsRow>
        <SettingsRow label="PLZ und Ort" field-id="zip_code">
          <div class="town">
            <InputText id="zip_code" v-model="localData.zip_code" aria-label="PLZ" inputmode="numeric" :disabled="locked" />
            <InputText id="city" v-model="localData.city" aria-label="Ort" :disabled="locked" fluid />
          </div>
        </SettingsRow>
      </div>
    </SettingsCard>

    <SettingsCard title="Anmeldung" :description="isNew ? 'Rollen gibst du nach dem Speichern.' : ''">
      <div>
        <SettingsRow label="Benutzername" field-id="username" required><InputText id="username" v-model="localData.username" autocomplete="off" required :disabled="locked" fluid /></SettingsRow>
        <SettingsRow :label="isNew ? 'Passwort' : 'Neues Passwort'" field-id="account-password" :required="isNew" :help-text="isNew ? '' : 'Leer lassen behält das bisherige'">
          <Password v-model="localData.password" input-id="account-password" toggle-mask :required="isNew" :disabled="locked" :input-props="{ autocomplete: 'new-password' }" fluid />
        </SettingsRow>
        <SettingsRow v-if="isNew" label="Konto aktiv" field-id="is_active" help-text="Nur aktive Konten können sich anmelden" compact><ToggleSwitch v-model="localData.is_active" input-id="is_active" :disabled="locked" /></SettingsRow>
        <SettingsRow label="Zugang zur Django-Verwaltung" field-id="is_staff" help-text="Nur für die Technik. Gibt in JF-Manager keine zusätzlichen Rechte" compact><ToggleSwitch v-model="localData.is_staff" input-id="is_staff" :disabled="locked" /></SettingsRow>
        <SettingsRow label="Notfallkonto" field-id="is_superuser" :help-text="isSelfSuperuser ? 'Dein eigenes Konto; das kann nur jemand anderes ändern' : 'Darf alles, unabhängig von Rollen'" compact>
          <ToggleSwitch v-model="localData.is_superuser" input-id="is_superuser" :disabled="locked || isSelfSuperuser || !authStore.user?.is_superuser" />
        </SettingsRow>
      </div>
    </SettingsCard>

    <SettingsCard title="Signatur" description="Steht unter E-Mails, die diese Person verschickt">
      <TiptapEditor v-if="signatureOpen" :model-value="localData.email_signature ?? ''" placeholder="Signatur eingeben …" :show-variables="false" @update:model-value="localData.email_signature = $event" />
      <Button v-else :label="localData.email_signature ? 'Signatur bearbeiten' : 'Signatur anlegen'" icon="pi pi-pencil" severity="secondary" outlined class="open-signature" :disabled="locked" @click="signatureOpen = true" />
    </SettingsCard>

    <SettingsCard v-if="!isNew && user?.id" title="Einwilligungen">
      <ConsentPanel :subject="{ field: 'user', id: user.id }" :can-edit="authStore.hasPerm('users.change_customuser')" :can-export="authStore.hasPerm('users.view_customuser')" />
    </SettingsCard>
  </form>
</template>

<script setup lang="ts">
import { ref, computed, watch } from 'vue'
import { useAdminStore } from '@/stores/admin'
import { useAuthStore } from '@/stores/auth'
import InputText from 'primevue/inputtext'
import ToggleSwitch from 'primevue/toggleswitch'
import Password from 'primevue/password'
import Button from 'primevue/button'
import Message from 'primevue/message'
import SettingsRow from '@/components/settings/atoms/SettingsRow.vue'
import SettingsCard from '@/components/settings/molecules/SettingsCard.vue'
import TiptapEditor from '@/components/emails/organisms/TiptapEditor.vue'
import ConsentPanel from '@/components/privacy/organisms/ConsentPanel.vue'
import { useSettingsForm } from '@/composables/useSettingsForms'
import type { AdminUserDetail, AdminUserWrite } from '@/types/admin'

interface Props {
  user?: AdminUserDetail | null
}

const props = withDefaults(defineProps<Props>(), { user: null })

const emit = defineEmits<{
  saved: [userId: number]
}>()

const adminStore = useAdminStore()
const authStore = useAuthStore()


const saving = ref(false)
const errorMessage = ref('')

const isNew = computed(() => !props.user)
const locked = computed(() => saving.value || !authStore.hasPerm(isNew.value ? 'users.add_customuser' : 'users.change_customuser'))
const signatureOpen = ref(false)

const isSelfSuperuser = computed(() => {
  const me = authStore.user
  return !isNew.value && me?.id === props.user?.id && me?.is_superuser === true
})

function buildDefault(): AdminUserWrite & { password?: string } {
  return {
    username: '',
    email: '',
    first_name: '',
    last_name: '',
    phone: '',
    mobile_phone: '',
    street: '',
    zip_code: '',
    city: '',
    is_staff: false,
    is_active: true,
    is_superuser: false,
    email_signature: '',
    group_ids: [],
    password: '',
  }
}

function fromUser(u: AdminUserDetail): AdminUserWrite & { password?: string } {
  return {
    username: u.username,
    email: u.email,
    first_name: u.first_name,
    last_name: u.last_name,
    phone: u.phone ?? '',
    mobile_phone: u.mobile_phone ?? '',
    street: u.street ?? '',
    zip_code: u.zip_code ?? '',
    city: u.city ?? '',
    is_staff: u.is_staff,
    is_active: u.is_active,
    is_superuser: u.is_superuser,
    email_signature: u.email_signature ?? '',
    group_ids: u.groups.map((g) => g.id),
    password: '',
  }
}

const localData = ref<AdminUserWrite & { password?: string }>(
  props.user ? fromUser(props.user) : buildDefault()
)

const original = ref(JSON.stringify(localData.value))

function reset() {
  localData.value = props.user ? fromUser(props.user) : buildDefault()
  original.value = JSON.stringify(localData.value)
  errorMessage.value = ''
}

watch(
  () => props.user,
  (u) => {
    reset()
    signatureOpen.value = Boolean(u) && signatureOpen.value
  }
)

async function handleSubmit() {
  saving.value = true
  errorMessage.value = ''
  try {
    const payload: AdminUserWrite = { ...localData.value }
    // Role assignments are saved independently with a reviewed fingerprint.
    // Profile saves must not restore stale organization groups.
    delete payload.group_ids
    // strip empty password
    if (!payload.password) {
      delete payload.password
    }
    let savedId: number
    if (isNew.value) {
      const created = await adminStore.createUser(payload)
      savedId = created.id
    } else {
      const updated = await adminStore.updateUser(props.user!.id, payload)
      savedId = updated.id
    }
    // Saved values are no open changes, so the page may move on.
    original.value = JSON.stringify(localData.value)
    emit('saved', savedId)
  } catch (err: unknown) {
    const e = err as { response?: { data?: Record<string, unknown> } }
    if (e?.response?.data) {
      const messages = Object.entries(e.response.data)
        .map(([k, v]) => `${k}: ${Array.isArray(v) ? v.join(', ') : v}`)
        .join('\n')
      errorMessage.value = messages
    } else {
      errorMessage.value = 'Fehler beim Speichern.'
    }
  } finally {
    saving.value = false
  }
}

const form = ref<HTMLFormElement | null>(null)
useSettingsForm({
  title: () => (isNew.value ? 'Neues Konto' : 'Konto'),
  dirty: () => JSON.stringify(localData.value) !== original.value,
  saving: () => saving.value,
  form,
  reset,
})
</script>

<style scoped>
.account-form { display: flex; flex-direction: column; gap: var(--jf-space-2); min-width: 0; }
.town { display: flex; gap: var(--jf-space-1); }
.town > :first-child { width: 6rem; flex-shrink: 0; }
.open-signature { align-self: flex-start; min-height: var(--jf-touch-target); }
.error-lines { white-space: pre-line; }
</style>

<template>
  <AppPage class="profile-view">
    <OverviewHeader
      title="Mein Profil"
      subtitle="Persönliche Einstellungen und Informationen"
    />

    <div v-if="loading" class="loading-container">
      <ProgressSpinner />
    </div>

    <Card v-else-if="user" class="profile-card">
      <template #content>
        <div class="profile-content">
          <!-- User Information -->
          <div class="profile-section">
            <h3>
              <i class="pi pi-user"></i>
              Benutzerinformationen
            </h3>
            <div class="info-grid">
              <div class="info-item">
                <label>Benutzername</label>
                <span>{{ user.username }}</span>
              </div>
              <div class="info-item">
                <label>Vollständiger Name</label>
                <span>{{ user.full_name || 'Nicht angegeben' }}</span>
              </div>
              <div class="info-item">
                <label>E-Mail</label>
                <ContactLink v-if="user.email" kind="email" :value="user.email" />
                <span v-else>Nicht angegeben</span>
              </div>
              <div class="info-item">
                <label>Anmeldemethode</label>
                <span>
                  <Tag
                    v-if="user.auth_source === 'ldap'"
                    value="LDAP"
                    severity="info"
                    icon="pi pi-server"
                  />
                  <Tag
                    v-else-if="user.auth_source === 'oidc'"
                    value="Single Sign-On"
                    severity="info"
                    icon="pi pi-sign-in"
                  />
                  <Tag
                    v-else
                    value="Lokal"
                    severity="secondary"
                    icon="pi pi-lock"
                  />
                </span>
              </div>
            </div>
            <Message
              v-if="user.auth_source && user.auth_source !== 'local'"
              severity="info"
              :closable="false"
              class="auth-source-info"
            >
              Ihr Konto wird über ein externes System ({{ user.auth_source === 'oidc' ? 'Single Sign-On / OIDC' : 'LDAP / Active Directory' }}) verwaltet.
              Passwortänderungen müssen direkt bei Ihrem Identitätsanbieter vorgenommen werden.
            </Message>
          </div>

          <Divider />

          <MfaSettings :setup-requested="route.query.mfa === 'setup'" />
          <Divider />

          <SessionDevices />
          <Divider />

          <DeviceSettings />
          <Divider />

          <NotificationPreferences />
          <Divider />

          <CalendarSubscriptions />
          <Divider />

          <!-- Email Signature -->
          <div class="profile-section">
            <h3>
              <i class="pi pi-envelope"></i>
              E-Mail-Signatur
            </h3>
            <p class="section-description">
              Ihre Signatur wird automatisch an alle E-Mails angehängt, die Sie über das System versenden.
            </p>
            <div class="form-field">
              <label for="signature">Signatur</label>
              <TiptapEditor
                v-model="signature"
                placeholder="Ihre E-Mail-Signatur eingeben..."
                :show-variables="false"
              />
            </div>
            <Button
              label="Signatur speichern"
              icon="pi pi-save"
              @click="saveSignature"
              :loading="saving"
              :disabled="signature === user.email_signature"
              severity="primary"
              class="mt-2"
            />
          </div>

          <Divider />

          <!-- Favorite Department -->
          <div class="profile-section" v-if="canChooseFavoriteDepartment">
            <h3>
              <i class="pi pi-building"></i>
              Standard-Abteilung
            </h3>
            <p class="section-description">
              Diese Abteilung wird beim Login automatisch ausgewählt.
              <span v-if="isOrgWideUser"> Ohne Auswahl wird "Alle Abteilungen" verwendet.</span>
            </p>
            <div class="form-field">
              <label for="favDept">Bevorzugte Abteilung</label>
              <Select
                id="favDept"
                v-model="favDepartment"
                :options="deptOptions"
                option-label="label"
                option-value="value"
                :placeholder="isOrgWideUser ? 'Alle Abteilungen (Standard)' : 'Abteilung wählen'"
                class="w-full"
              />
            </div>
            <Button
              label="Standard-Abteilung speichern"
              icon="pi pi-save"
              @click="saveFavDepartment"
              :loading="savingFavDept"
              :disabled="favDepartment === user.favorite_department"
              severity="primary"
              class="mt-2"
            />
          </div>

          <Divider v-if="canChooseFavoriteDepartment" />

          <!-- Permissions -->
          <div class="profile-section" v-if="user.permissions && user.permissions.length > 0">
            <h3>
              <i class="pi pi-shield"></i>
              Berechtigungen
            </h3>
            <div class="permissions-list">
              <Tag
                v-for="permission in user.permissions"
                :key="permission"
                :value="permission"
                severity="secondary"
              />
            </div>
          </div>
        </div>
      </template>
    </Card>
  </AppPage>
</template>

<script setup lang="ts">
import AppPage from '@/components/layout/AppPage.vue'
import ContactLink from '@/components/common/ContactLink.vue'
import { ref, computed, onMounted } from 'vue'
import { useToast } from 'primevue/usetoast'
import { useAuthStore } from '@/stores/auth'
import { useDepartmentsStore } from '@/stores/departments'
import Card from 'primevue/card'
import Button from 'primevue/button'
import Divider from 'primevue/divider'
import Tag from 'primevue/tag'
import Message from 'primevue/message'
import Select from 'primevue/select'
import ProgressSpinner from 'primevue/progressspinner'
import OverviewHeader from '@/components/layout/OverviewHeader.vue'
import TiptapEditor from '@/components/emails/organisms/TiptapEditor.vue'
import { userApi } from '@/api/user'
import DeviceSettings from '@/components/DeviceSettings.vue'
import NotificationPreferences from '@/components/notifications/NotificationPreferences.vue'
import MfaSettings from '@/components/MfaSettings.vue'
import CalendarSubscriptions from '@/components/CalendarSubscriptions.vue'
import SessionDevices from '@/components/security/SessionDevices.vue'
import { useRoute } from 'vue-router'
import { getApiErrorMessage } from '@/utils/apiError'

const route = useRoute()
const toast = useToast()
const authStore = useAuthStore()
const departmentsStore = useDepartmentsStore()

const user = ref(authStore.user)
const signature = ref(user.value?.email_signature || '')
const loading = ref(false)
const saving = ref(false)

// Favorite department
const favDepartment = ref<number | null>(user.value?.favorite_department ?? null)
const savingFavDept = ref(false)

const isOrgWideUser = computed(() => authStore.isOrgWide)
const canChooseFavoriteDepartment = computed(
  () => isOrgWideUser.value || (user.value?.department_roles?.length ?? 0) > 0,
)

const allowedDepartmentIds = computed(() => {
  if (isOrgWideUser.value) {
    return new Set(departmentsStore.departments.map((d) => d.id))
  }
  return new Set((user.value?.department_roles ?? []).map((r) => r.department_id))
})

const deptOptions = computed(() => {
  const filtered = departmentsStore.departments
    .filter((d) => allowedDepartmentIds.value.has(d.id))
    .map((d) => ({
      label: `${d.name} (${d.code})`,
      value: d.id,
    }))

  if (isOrgWideUser.value) {
    return [{ label: 'Alle Abteilungen (Standard)', value: null }, ...filtered]
  }
  return filtered
})

const saveSignature = async () => {
  if (!user.value) return

  saving.value = true
  try {
    await userApi.updateProfile({
      email_signature: signature.value
    })

    // Update local user object
    if (user.value) {
      user.value.email_signature = signature.value
    }

    // Refresh user data in auth store
    await authStore.fetchUser()

    toast.add({
      severity: 'success',
      summary: 'Erfolg',
      detail: 'Signatur erfolgreich gespeichert',
      life: 3000
    })
  } catch (err) {
    toast.add({
      severity: 'error',
      summary: 'Fehler',
      detail: getApiErrorMessage(err, 'Signatur konnte nicht gespeichert werden'),
      life: 8000
    })
  } finally {
    saving.value = false
  }
}

const saveFavDepartment = async () => {
  if (!user.value) return
  savingFavDept.value = true
  try {
    await userApi.updateProfile({ favorite_department: favDepartment.value })
    if (user.value) {
      user.value.favorite_department = favDepartment.value
    }
    await authStore.fetchUser()
    toast.add({
      severity: 'success',
      summary: 'Erfolg',
      detail: 'Standard-Abteilung gespeichert',
      life: 3000,
    })
  } catch (err) {
    toast.add({
      severity: 'error',
      summary: 'Fehler',
      detail: getApiErrorMessage(err, 'Standard-Abteilung konnte nicht gespeichert werden'),
      life: 8000,
    })
  } finally {
    savingFavDept.value = false
  }
}

onMounted(async () => {
  if (!user.value) {
    loading.value = true
    try {
      await authStore.fetchUser()
      user.value = authStore.user
      signature.value = user.value?.email_signature || ''
      favDepartment.value = user.value?.favorite_department ?? null
    } catch {
    } finally {
      loading.value = false
    }
  }
})
</script>

<style scoped>
.loading-container {
  display: flex;
  justify-content: center;
  align-items: center;
  min-height: 400px;
}

.profile-card {
  margin-top: 1rem;
}

.profile-content {
  padding: 1rem;
}

.profile-section {
  margin-bottom: 2rem;
}

.profile-section:last-child {
  margin-bottom: 0;
}

.profile-section h3 {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  color: var(--text-color);
  margin-bottom: 1rem;
}

.section-description {
  color: var(--text-color-secondary);
  margin-bottom: 1rem;
  font-size: 0.95rem;
}

.info-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(250px, 1fr));
  gap: 1rem;
}

.info-item {
  display: flex;
  flex-direction: column;
  gap: 0.25rem;
}

.info-item label {
  font-weight: 600;
  color: var(--text-color-secondary);
  font-size: 0.875rem;
}

.info-item span {
  color: var(--text-color);
}

.form-field {
  margin-bottom: 1rem;
}

.form-field label {
  display: block;
  margin-bottom: 0.5rem;
  font-weight: 600;
  color: var(--text-color);
}

.permissions-list {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem;
}

@media (max-width: 768px) {
  .profile-content {
    padding: 0.5rem;
  }

  .info-grid {
    grid-template-columns: 1fr;
  }
}
</style>

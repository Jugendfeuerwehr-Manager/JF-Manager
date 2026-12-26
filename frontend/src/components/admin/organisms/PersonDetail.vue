<template>
  <div ref="root" class="person-detail">
    <OverviewHeader :title="name" :subtitle="subtitle">
      <template #leading><InitialsBadge :name="name" large /></template>
      <template v-if="locked" #badge><StatusBadge label="Gesperrt" severity="warning" icon="pi pi-ban" /></template>
    </OverviewHeader>
    <SegmentedControl v-if="views.length > 1" v-model="view" class="views" label="Ansicht" :options="views" />

    <StateView v-if="failed" kind="error" title="Das Konto konnte nicht geladen werden" :message="failed" @retry="load" />
    <PersonAccount v-else-if="view === 'account' && account" :user="account" @changed="reload" @removed="emit('removed')" />
    <template v-else-if="view !== 'account' && seesRights">
      <Message v-if="portal" severity="info" :closable="false">Das ist ein Portalzugang. Er sieht nur das Portal und braucht deshalb keine Rolle.</Message>
      <StateView v-else-if="rights.loading || (catalog.loading && !catalog.catalog)" kind="loading" title="Rollen und Rechte werden geladen …" />
      <Message v-else-if="locked" severity="info" :closable="false">Das Konto ist gesperrt. Rollen und Rechte siehst du wieder, sobald es aktiv ist.</Message>
      <StateView v-else-if="rights.error && !rights.roles.length" kind="error" :message="rights.error" @retry="rights.load(personId)" />
      <div v-else class="columns" :class="{ 'columns--wide': wide }">
        <div v-if="wide || view === 'roles'" class="column">
          <Message v-if="catalog.error" severity="warn" :closable="false">{{ catalog.error }} Rechte stehen hier mit ihrem technischen Namen.</Message>
          <PersonRolesCard :person-name="firstName" :readonly="isSelf" :readonly-hint="ownHint" @changed="emit('changed')" />
          <PersonExceptionsCard :person-name="firstName" :readonly="isSelf" />
        </div>
        <div v-if="wide || view === 'rights'" class="column"><PersonRightsCard :person-name="firstName" :readonly="isSelf" /></div>
      </div>
    </template>
    <StateView v-else kind="loading" title="Konto wird geladen …" />
  </div>
</template>

<script setup lang="ts">
import { computed, onUnmounted, ref, watch } from 'vue'
import Message from 'primevue/message'
import InitialsBadge from '@/components/admin/atoms/InitialsBadge.vue'
import PersonAccount from '@/components/admin/organisms/PersonAccount.vue'
import SegmentedControl from '@/components/common/SegmentedControl.vue'
import StateView from '@/components/common/StateView.vue'
import StatusBadge from '@/components/common/StatusBadge.vue'
import OverviewHeader from '@/components/layout/OverviewHeader.vue'
import PersonExceptionsCard from '@/components/rights/organisms/PersonExceptionsCard.vue'
import PersonRightsCard from '@/components/rights/organisms/PersonRightsCard.vue'
import PersonRolesCard from '@/components/rights/organisms/PersonRolesCard.vue'
import { useElementWidth } from '@/composables/useElementWidth'
import { useAdminStore } from '@/stores/admin'
import { useAuthStore } from '@/stores/auth'
import { usePermissionCatalogStore } from '@/stores/permissionCatalog'
import { useUserRightsStore } from '@/stores/userRights'
import type { AdminUserDetail } from '@/types/admin'
import { getApiErrorMessage } from '@/utils/apiError'

/** One person: roles, what they add up to, and the account. */
const props = defineProps<{ personId: number; fallbackName: string }>()
const emit = defineEmits<{ changed: []; removed: [] }>()

type View = 'roles' | 'rights' | 'account'

const admin = useAdminStore()
const auth = useAuthStore()
const catalog = usePermissionCatalogStore()
const rights = useUserRightsStore()

const root = ref<HTMLElement | null>(null)
const width = useElementWidth(root)
const wide = computed(() => width.value >= 720)

const account = ref<AdminUserDetail | null>(null)
const failed = ref('')
const chosen = ref<View>('roles')

const isSelf = computed(() => auth.user?.id === props.personId)
const seesAccount = computed(() => auth.hasPerm('users.view_customuser'))
/** Whoever assigns roles may look up others; everybody the own rights. */
const seesRights = computed(() => isSelf.value || auth.hasPerm('departments.can_assign_roles') || auth.hasPerm('departments.can_delegate_roles'))

/** The server explains the rights of active accounts only. */
const locked = computed(() => account.value !== null && !account.value.is_active)

const portal = computed(() => account.value?.account_kind === 'portal')

const name = computed(() => account.value?.full_name || account.value?.username || props.fallbackName)
const firstName = computed(() => account.value?.first_name || name.value.split(' ')[0] || 'diese Person')
const ownHint = computed(() => (rights.options ? 'Das bist du. Deine eigenen Rollen kann nur eine andere berechtigte Person ändern.' : 'Rollen vergibt deine Leitung.'))
const subtitle = computed(() => {
  if (!account.value) return isSelf.value ? 'Deine Rollen und Rechte' : undefined
  const seen = account.value.last_login
    ? `zuletzt angemeldet am ${new Date(account.value.last_login).toLocaleDateString('de-DE')}`
    : 'noch nie angemeldet'
  return `${account.value.username} · ${seen}`
})

const views = computed(() => {
  const list: { value: View; label: string }[] = []
  if (seesRights.value && wide.value) list.push({ value: 'roles', label: 'Rollen & Rechte' })
  if (seesRights.value && !wide.value) list.push({ value: 'roles', label: 'Rollen' })
  if (seesRights.value && !wide.value && !portal.value) list.push({ value: 'rights', label: 'Rechte' })
  if (seesAccount.value) list.push({ value: 'account', label: 'Konto' })
  return list
})
const view = computed({
  get: () => views.value.find(entry => entry.value === chosen.value)?.value ?? views.value[0]?.value ?? 'roles',
  set: (value: View) => { chosen.value = value },
})

async function loadAccount() {
  if (!seesAccount.value) return
  const id = props.personId
  failed.value = ''
  try {
    const loaded = await admin.fetchUser(id)
    if (id === props.personId) account.value = loaded
  } catch (error) {
    if (id === props.personId) failed.value = getApiErrorMessage(error, 'Bitte erneut versuchen.')
  }
}

async function load() {
  account.value = null
  await loadAccount()
  if (!seesRights.value || locked.value || portal.value) return
  void catalog.load()
  await rights.load(props.personId)
}

async function reload() {
  emit('changed')
  await loadAccount()
  if (seesRights.value && !locked.value && !portal.value) await rights.load(props.personId)
}

watch(() => props.personId, () => { rights.clear(); void load() }, { immediate: true })
onUnmounted(() => rights.clear())
</script>

<style scoped>
.person-detail { display: flex; flex-direction: column; gap: var(--jf-space-2); min-width: 0; }
.views { max-width: 26rem; }
.views :deep(button) { min-height: var(--jf-touch-target); }
.columns { display: grid; gap: var(--jf-space-2); }
.columns--wide { grid-template-columns: minmax(0, 1fr) minmax(0, 1.25fr); align-items: start; }
.column { display: flex; flex-direction: column; gap: var(--jf-space-2); min-width: 0; }
</style>

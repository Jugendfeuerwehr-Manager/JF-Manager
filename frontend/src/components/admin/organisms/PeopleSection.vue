<template>
  <OverviewHeader
    v-if="split || !open"
    :eyebrow="isMobile ? undefined : 'Zugang'"
    :back-to="isMobile && hasList ? '/settings' : undefined"
    back-label="Einstellungen"
    :title="hasList ? 'Personen' : 'Meine Rechte'"
    :subtitle="hasList ? 'Konten, Rollen und Rechte je Person' : 'Was du in welcher Abteilung darfst'"
  >
    <template v-if="mayAdd" #actions><Button label="Neues Konto" icon="pi pi-user-plus" @click="router.push('/settings/people/neu')" /></template>
  </OverviewHeader>
  <PageBackLink v-else to="/settings/people" label="Personen" />

  <PersonDetail v-if="!hasList && ownId" :person-id="ownId" :fallback-name="ownName" />
  <MasterDetail v-else-if="hasList" :open="open" :split="split" list-label="Personen">
    <template #list>
      <label class="search">
        <i class="pi pi-search" aria-hidden="true" />
        <input v-model="search" type="search" aria-label="Person suchen" placeholder="Person suchen" />
      </label>
      <div v-if="filters.length > 1" class="filters" role="group" aria-label="Filter">
        <button v-for="filter in filters" :key="filter.key" type="button" class="chip" :aria-pressed="filter.key === activeFilter" @click="chosenFilter = filter.key">{{ filter.label }}</button>
      </div>
      <Message v-if="error" severity="error" :closable="false">{{ error }}</Message>
      <StateView v-if="loading && !people.length" kind="loading" title="Personen werden geladen …" />
      <EntryList v-else :entries="entries" :active-key="personParam" empty-text="Niemand gefunden. Suche oder Filter ändern." />
    </template>
    <template #detail>
      <template v-if="personParam === 'neu' && mayAdd">
        <OverviewHeader title="Neues Konto" subtitle="Danach gibst du der Person eine Rolle." />
        <UserDetailForm @saved="created" />
      </template>
      <PersonDetail v-else-if="personId" :person-id="personId" :fallback-name="people.find(person => person.id === personId)?.name ?? 'Person'" @changed="load" @removed="router.replace('/settings/people')" />
      <StateView v-else kind="empty" title="Person auswählen" message="Rechts siehst du dann ihre Rollen, was sie damit darf, und ihr Konto." />
    </template>
  </MasterDetail>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import Button from 'primevue/button'
import Message from 'primevue/message'
import UserDetailForm from '@/components/admin/molecules/UserDetailForm.vue'
import PersonDetail from '@/components/admin/organisms/PersonDetail.vue'
import StateView from '@/components/common/StateView.vue'
import OverviewHeader from '@/components/layout/OverviewHeader.vue'
import PageBackLink from '@/components/layout/PageBackLink.vue'
import EntryList, { type ListEntry } from '@/components/settings/molecules/EntryList.vue'
import MasterDetail from '@/components/settings/molecules/MasterDetail.vue'
import { useMobile } from '@/composables/useMobile'
import { useAdminStore } from '@/stores/admin'
import { useAuthStore } from '@/stores/auth'
import { useUserRightsStore } from '@/stores/userRights'
import type { AdminUserRole } from '@/types/admin'
import { getApiErrorMessage } from '@/utils/apiError'
import { rolesSummary } from '@/utils/personLabels'

/** People with their roles; delegates see the people they may give roles, others only themselves. */
interface Person {
  id: number
  name: string
  username: string
  active: boolean
  superuser: boolean
  portal: boolean
  /** Null: this account may not see role assignments. */
  roles: AdminUserRole[] | null
  secondFactor: boolean | null
}

const route = useRoute()
const router = useRouter()
const admin = useAdminStore()
const auth = useAuthStore()
const rights = useUserRightsStore()
const { isMobile } = useMobile(1024)
const { isMobile: narrow } = useMobile(900)

const search = ref('')
const chosenFilter = ref('all')
const loading = ref(false)
const error = ref('')

const split = computed(() => !narrow.value)
const personParam = computed(() => String(route.params.personId ?? ''))
const personId = computed(() => Number(personParam.value) || 0)
const open = computed(() => personParam.value !== '')
const ownId = computed(() => auth.user?.id ?? 0)
const ownName = computed(() => [auth.user?.first_name, auth.user?.last_name].filter(Boolean).join(' ') || auth.user?.username || 'Du')

const seesAccounts = computed(() => auth.hasPerm('users.view_customuser'))
const assigns = computed(() => auth.hasPerm('departments.can_assign_roles') || auth.hasPerm('departments.can_delegate_roles'))
const hasList = computed(() => seesAccounts.value || assigns.value)
const mayAdd = computed(() => auth.hasPerm('users.add_customuser'))

/** The options of the rights store are reset with each person, the list is not. */
const delegatePeople = ref<{ id: number; name: string }[]>([])
const people = computed<Person[]>(() => {
  if (seesAccounts.value) {
    return admin.users
      .map(user => ({
        id: user.id,
        name: user.full_name || user.username,
        username: user.username,
        active: user.is_active,
        superuser: user.is_superuser,
        portal: user.account_kind === 'portal',
        roles: user.roles ?? null,
        secondFactor: user.mfa_enabled ?? null,
      }))
      .sort((a, b) => a.name.localeCompare(b.name, 'de'))
  }
  const plain = { username: '', active: true, superuser: false, portal: false, roles: null, secondFactor: null }
  return [{ id: ownId.value, name: ownName.value, ...plain }, ...delegatePeople.value.map(person => ({ ...person, ...plain }))]
})

const withoutRole = (person: Person) => person.active && !person.superuser && !person.portal && person.roles?.length === 0

const filters = computed(() => {
  const list: { key: string; label: string; match: (person: Person) => boolean }[] = [{ key: 'all', label: 'Alle', match: () => true }]
  const lost = people.value.filter(withoutRole).length
  if (lost) list.push({ key: 'none', label: `Ohne Rolle (${lost})`, match: withoutRole })
  const departments = new Map<number, string>()
  for (const person of people.value) for (const role of person.roles ?? []) if (role.department_id !== null) departments.set(role.department_id, role.department)
  for (const [id, name] of [...departments].sort((a, b) => a[1].localeCompare(b[1], 'de'))) {
    list.push({ key: `department:${id}`, label: name, match: person => Boolean(person.roles?.some(role => role.department_id === id)) })
  }
  if (people.value.some(person => person.active && person.secondFactor === false)) {
    list.push({ key: 'factor', label: 'Ohne Zwei-Faktor', match: person => person.active && person.secondFactor === false })
  }
  if (people.value.some(person => person.portal)) list.push({ key: 'portal', label: 'Portal', match: person => person.portal })
  if (people.value.some(person => !person.active)) list.push({ key: 'locked', label: 'Gesperrt', match: person => !person.active })
  return list
})
const activeFilter = computed(() => filters.value.find(filter => filter.key === chosenFilter.value)?.key ?? 'all')

const entries = computed<ListEntry[]>(() => {
  const words = search.value.toLocaleLowerCase('de').split(/\s+/).filter(Boolean)
  const match = filters.value.find(filter => filter.key === activeFilter.value)?.match
  return people.value
    .filter(person => !match || match(person))
    .filter(person => {
      const text = `${person.name} ${person.username} ${rolesSummary(person.roles ?? [])}`.toLocaleLowerCase('de')
      return words.every(word => text.includes(word))
    })
    .map(person => ({
      key: String(person.id),
      to: `/settings/people/${person.id}`,
      title: person.id === ownId.value ? `${person.name} (du)` : person.name,
      subtitle: rolesSummary(person.roles ?? []) || person.username,
      initialsOf: person.name,
      badge: badgeOf(person),
    }))
})

function badgeOf(person: Person): ListEntry['badge'] {
  if (!person.active) return { label: 'Gesperrt', severity: 'neutral' }
  if (person.superuser) return { label: 'Notfallkonto', severity: 'info' }
  if (person.portal) return { label: 'Portal', severity: 'neutral' }
  if (withoutRole(person)) return { label: 'Ohne Rolle', severity: 'warning' }
  return undefined
}

async function load() {
  loading.value = true
  error.value = ''
  try {
    if (seesAccounts.value) await admin.fetchAllUsers()
    else if (assigns.value) {
      await rights.loadOptions()
      delegatePeople.value = rights.options?.people ?? []
    }
  } catch (e) {
    error.value = getApiErrorMessage(e, 'Die Personen konnten nicht geladen werden.')
  } finally {
    loading.value = false
  }
}

async function created(id: number) {
  await router.replace(`/settings/people/${id}`)
  void load()
}

onMounted(load)
</script>

<style scoped>
.search { display: flex; align-items: center; gap: var(--jf-space-1); min-height: var(--jf-touch-target); padding: 0 var(--jf-space-1-5); border: 1px solid var(--p-form-field-border-color); border-radius: var(--jf-radius-md); background: var(--p-form-field-background); color: var(--jf-color-text-muted); }
.search:focus-within { outline: var(--jf-focus-ring); outline-offset: 2px; }
.search input { flex: 1; min-width: 0; border: 0; outline: 0; background: transparent; color: var(--jf-color-text); font: inherit; }
.filters { display: flex; gap: var(--jf-space-1); overflow-x: auto; padding: 2px; scrollbar-width: none; }
.chip { flex-shrink: 0; min-height: var(--jf-touch-target); padding: 0 var(--jf-space-2); border: 1px solid var(--p-form-field-border-color); border-radius: 999px; background: var(--jf-color-card); color: var(--jf-color-text); font: inherit; font-size: var(--jf-text-sm); font-weight: var(--jf-weight-semibold); white-space: nowrap; cursor: pointer; }
.chip[aria-pressed='true'] { border-color: var(--jf-color-primary); background: var(--jf-color-selected); color: var(--jf-color-selected-text); }
.chip:focus-visible { outline: var(--jf-focus-ring); outline-offset: 1px; }
</style>

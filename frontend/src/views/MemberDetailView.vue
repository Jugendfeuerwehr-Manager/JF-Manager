<template>
  <AppPage class="member-detail">
    <StateView v-if="loading && !member" kind="loading" title="Mitglied wird geladen …" />

    <template v-else-if="member">
      <PageBackLink to="/members" label="Mitglieder" class="page-back" />

      <section class="detail-card profile-head" aria-labelledby="member-name">
        <PrivateAvatar
          :image="member.avatar_url"
          :label="member.avatar_url ? undefined : initials"
          shape="circle"
          class="profile-head__avatar"
        />
        <div class="profile-head__info">
          <div class="profile-head__title">
            <h1 id="member-name">{{ member.full_name }}</h1>
            <MemberStatusBadge :status="member.status" />
            <StatusBadge v-if="expiringQualification" class="profile-head__mobile-only" severity="warning" :label="`${expiringQualification} läuft ab`" />
          </div>
          <ul class="profile-head__meta">
            <li v-if="member.birthday || member.age"><i class="pi pi-calendar" aria-hidden="true"></i><span>{{ member.age }} Jahre<span v-if="member.birthday" class="profile-head__extra"> · geb. {{ formatDate(member.birthday) }}</span></span></li>
            <li v-if="member.groups?.length"><i class="pi pi-users" aria-hidden="true"></i>{{ groupNames(member.groups) }}</li>
            <li v-if="member.joined" class="profile-head__extra"><i class="pi pi-sign-in" aria-hidden="true"></i>Mitglied seit {{ formatDate(member.joined) }}</li>
            <li v-if="member.left_at"><i class="pi pi-sign-out" aria-hidden="true"></i>Ausgetreten am {{ formatDate(member.left_at) }}<template v-if="member.anonymize_due"> · Anonymisierung am {{ formatDate(member.anonymize_due) }}</template></li>
            <li v-if="member.anonymized_at"><i class="pi pi-eye-slash" aria-hidden="true"></i>Anonymisiert am {{ formatDate(member.anonymized_at) }}</li>
          </ul>
        </div>
        <div class="profile-head__actions">
          <Button
            icon="pi pi-ellipsis-v"
            text
            severity="secondary"
            aria-label="Weitere Aktionen"
            aria-haspopup="true"
            aria-controls="member_actions_menu"
            :disabled="!complete"
            @click="toggleMenu"
          />
          <Menu id="member_actions_menu" ref="menu" :model="menuItems" :popup="true" />
          <Button label="Bearbeiten" icon="pi pi-pencil" @click="navigateToEdit" />
        </div>
        <div v-if="primaryContact || primaryEmail" class="profile-head__quick">
          <a v-if="primaryContact" :href="telHref(primaryContact.phone)" class="quick-action quick-action--primary">
            <i class="pi pi-phone" aria-hidden="true"></i>{{ primaryContact.parent.name }} anrufen
          </a>
          <a v-if="primaryEmail" :href="`mailto:${primaryEmail}`" class="quick-action">
            <i class="pi pi-envelope" aria-hidden="true"></i>E-Mail
          </a>
        </div>
      </section>

      <section v-if="facts.length" class="facts" aria-label="Auf einen Blick">
        <button v-for="fact in facts" :key="fact.tab" type="button" class="detail-card fact" @click="activeTab = fact.tab">
          <span class="fact__label">{{ fact.label }}</span>
          <span class="fact__value">{{ fact.value }}</span>
          <StatusBadge :label="fact.note" :severity="fact.severity" />
        </button>
      </section>

      <div class="detail-columns">
        <div class="detail-main">
        <!-- Health data sits in the main column: it matters at exercises and trips. -->
        <div v-if="!complete && authStore.hasPerm('members.view_member_health')" class="detail-card health-room"></div>
        <HealthNotesCard
          v-else-if="member.has_health_notes !== undefined"
          :member-id="memberId"
          :has-notes="!!member.has_health_notes"
          :can-edit="authStore.hasPerm('members.change_member')"
        />
        <section class="detail-card detail-tabs" aria-label="Bereiche">
          <Tabs v-model:value="activeTab" lazy scrollable>
            <TabList>
              <Tab v-for="tab in tabs" :key="tab.value" :value="tab.value">
                {{ tab.label }}<span v-if="tab.count" class="tab-count">{{ tab.count }}</span>
              </Tab>
            </TabList>
            <TabPanels>
              <TabPanel value="overview">
                <div class="overview">
                  <section v-if="sources.attendance.enabled" class="overview-block" aria-labelledby="attendance-heading">
                    <header class="overview-block__header">
                      <h2 id="attendance-heading">Teilnahme</h2>
                      <button type="button" class="text-link" @click="activeTab = 'attendance'">Alle Dienste</button>
                    </header>
                    <WhenVisible @visible="show('attendance')">
                    <StateView v-if="sources.attendance.state" :kind="sources.attendance.state" class="compact-state" @retry="loadAttendance" />
                    <template v-else-if="recentAttendance.length">
                      <ol class="attendance-strip" :aria-label="attendanceSummaryText">
                        <li v-for="record in recentAttendance" :key="record.id" :class="`attendance-mark attendance-mark--${record.state ?? 'none'}`" :title="`${formatDate(record.service_date)}: ${record.state_display}`">
                          <span class="attendance-mark__box"><i :class="attendanceIcon(record.state)" aria-hidden="true"></i></span>
                          <span class="attendance-mark__day">{{ formatDay(record.service_date) }}</span>
                          <span class="visually-hidden">{{ attendanceLabel(record) }}</span>
                        </li>
                      </ol>
                      <p class="muted">{{ attendanceSummaryText }}</p>
                    </template>
                    <p v-else class="muted">Noch keine Anwesenheiten erfasst.</p>
                    </WhenVisible>
                  </section>

                  <section v-if="sources.qualifications.enabled" class="overview-block" aria-labelledby="qualifications-heading">
                    <header class="overview-block__header">
                      <h2 id="qualifications-heading">Qualifikationen</h2>
                      <button type="button" class="text-link" @click="activeTab = 'qualifications'">Verwalten</button>
                    </header>
                    <WhenVisible @visible="show('qualifications')">
                    <StateView v-if="sources.qualifications.state" :kind="sources.qualifications.state" class="compact-state" @retry="loadQualifications" />
                    <ul v-else-if="qualifications.length" class="row-list">
                      <li v-for="qualification in qualifications.slice(0, 5)" :key="qualification.id" class="row-list__item">
                        <span class="row-list__text">
                          <span class="row-list__title">{{ qualification.type_name }}</span>
                          <span class="row-list__meta">{{ qualificationMeta(qualification) }}</span>
                        </span>
                        <StatusBadge v-bind="qualificationStatus(qualification)" />
                      </li>
                    </ul>
                    <p v-else class="muted">Keine Qualifikationen hinterlegt.</p>
                    </WhenVisible>
                  </section>

                  <section class="overview-block" aria-labelledby="events-heading">
                    <header class="overview-block__header">
                      <h2 id="events-heading">Einträge</h2>
                      <button type="button" class="text-link" @click="activeTab = 'events'">Alle Einträge</button>
                    </header>
                    <WhenVisible @visible="show('events')">
                    <StateView v-if="sources.events.state" :kind="sources.events.state" class="compact-state" @retry="loadEvents" />
                    <ol v-else-if="events.length" class="row-list">
                      <li v-for="event in events.slice(0, 3)" :key="event.id" class="row-list__item row-list__item--dated">
                        <span class="row-list__date">{{ formatDate(event.datetime) }}</span>
                        <span class="row-list__text">
                          <span class="row-list__title">{{ event.title ? `${event.event_type?.name ?? 'Eintrag'}: ${event.title}` : (event.event_type?.name ?? 'Eintrag') }}</span>
                          <span v-if="noteExcerpt(event)" class="row-list__meta">{{ noteExcerpt(event) }}</span>
                        </span>
                      </li>
                    </ol>
                    <p v-else class="muted">Noch keine Einträge.</p>
                    </WhenVisible>
                  </section>
                </div>
              </TabPanel>
              <TabPanel value="qualifications">
                <QualificationDuplicatesPanel v-if="authStore.hasPerm('qualifications.change_qualification')" :member-id="memberId" @merged="qualificationsKey++" />
                <QualificationsManager :key="qualificationsKey" :member-id="memberId" />
              </TabPanel>
              <TabPanel value="specialtasks">
                <SpecialTasksManager :member-id="memberId" />
              </TabPanel>
              <TabPanel value="events">
                <EventsManager
                  :member-id="memberId"
                  :member-name="member?.name"
                  :can-manage-parent-notes="!!member?.can_manage_parent_notes"
                />
              </TabPanel>
              <TabPanel value="membership">
                <MembershipTimeline
                  :key="membershipKey"
                  :member-id="memberId"
                  :can-edit="authStore.hasPerm('members.change_member')"
                />
              </TabPanel>
              <TabPanel value="attendance">
                <AttendanceTab :member-id="memberId" />
              </TabPanel>
              <TabPanel value="equipment">
                <MemberEquipmentTab :member-id="memberId" />
              </TabPanel>
              <TabPanel value="attachments">
                <AttachmentsManager :member-id="memberId" />
              </TabPanel>
            </TabPanels>
          </Tabs>
        </section>
        </div>

        <aside class="detail-aside">
          <section class="detail-card aside-card" aria-labelledby="emergency-heading">
            <h2 id="emergency-heading">Im Notfall erreichen</h2>
            <StateView v-if="loadingParents && !parents.length" kind="loading" title="Kontakte werden geladen …" class="compact-state" />
            <ul v-else-if="parents.length" class="contact-list">
              <li v-for="parent in parents" :key="parent.id" class="contact">
                <span class="contact__text">
                  <span class="contact__name">{{ parent.full_name }}</span>
                  <span class="contact__meta">{{ reachableNumber(parent) || 'Keine Telefonnummer hinterlegt' }}</span>
                </span>
                <a
                  v-if="reachableNumber(parent)"
                  :href="telHref(reachableNumber(parent))"
                  class="contact__action contact__action--call"
                  :aria-label="`${parent.full_name} anrufen`"
                ><i class="pi pi-phone" aria-hidden="true"></i><span>Anrufen</span></a>
                <router-link
                  v-else
                  :to="`/parents/${parent.id}/edit`"
                  class="contact__action"
                  :aria-label="`Telefonnummer für ${parent.full_name} ergänzen`"
                >Nummer ergänzen</router-link>
              </li>
            </ul>
            <p v-else class="muted">Keine Elternkontakte hinterlegt.</p>
            <router-link :to="`/members/${memberId}/edit`" class="text-link">Kontakte verwalten</router-link>
          </section>

          <section class="detail-card aside-card" aria-labelledby="master-data-heading">
            <h2 id="master-data-heading">Stammdaten</h2>
            <dl class="kv">
              <dt>Anschrift</dt>
              <dd>{{ complete || member.street !== undefined ? address || '–' : '…' }}</dd>
              <dt>E-Mail</dt>
              <dd><ContactLink kind="email" :value="member.email" /></dd>
              <dt>Telefon</dt>
              <dd><ContactLink kind="phone" :value="member.phone" /></dd>
              <dt>Mobil</dt>
              <dd><ContactLink kind="phone" :value="member.mobile" /></dd>
              <dt>Ausweis-Nr.</dt>
              <dd>{{ complete ? member.identityCardNumber || '–' : '…' }}</dd>
              <!-- Without the right the field is missing; that must not read as "cannot swim". -->
              <template v-if="!complete || member.canSwimm !== undefined">
              <dt>Schwimmen</dt>
              <dd v-if="member.canSwimm === undefined">…</dd>
              <dd v-else class="kv__flag">
                <i :class="member.canSwimm ? 'pi pi-check-circle kv__flag--yes' : 'pi pi-times-circle kv__flag--no'" aria-hidden="true"></i>
                {{ member.canSwimm ? 'Kann schwimmen' : 'Kann nicht schwimmen' }}
              </dd>
              </template>
            </dl>
          </section>

          <section v-if="extraRows.length" class="detail-card aside-card" aria-labelledby="extra-fields-heading">
            <h2 id="extra-fields-heading">Zusatzangaben</h2>
            <dl class="kv">
              <template v-for="row in extraRows" :key="row.key">
                <dt>{{ row.label }}</dt>
                <dd>{{ row.value }}</dd>
              </template>
            </dl>
          </section>

          <section class="detail-card aside-card">
            <WhenVisible><ChangeLogCard kind="member" :record-id="memberId" /></WhenVisible>
          </section>

          <section class="detail-card aside-card">
            <WhenVisible><ConsentPanel :subject="{ field: 'member', id: memberId }" :can-edit="authStore.hasPerm('members.change_member')" :can-export="authStore.hasPerm('members.export_member')" /></WhenVisible>
          </section>

          <section v-if="canLinkAccounts" class="detail-card aside-card">
            <WhenVisible><AccountLinkCard kind="member" :record-id="memberId" :record-name="`${member.name} ${member.lastname}`" /></WhenVisible>
          </section>

          <section v-if="member.notes !== undefined" class="detail-card aside-card" aria-labelledby="notes-heading">
            <div class="aside-card__title">
              <i class="pi pi-shield" aria-hidden="true"></i>
              <h2 id="notes-heading">Hinweise und Bemerkungen</h2>
            </div>
            <template v-if="member.notes">
              <p v-if="!notesVisible" class="muted">Bemerkungen sind hinterlegt und bleiben ausgeblendet, bis du sie anzeigst.</p>
              <p v-else id="member-notes" class="notes">{{ member.notes }}</p>
              <Button
                :label="notesVisible ? 'Ausblenden' : 'Bemerkungen anzeigen'"
                severity="secondary"
                outlined
                class="aside-card__button"
                aria-controls="member-notes"
                :aria-expanded="notesVisible"
                @click="notesVisible = !notesVisible"
              />
            </template>
            <p v-else class="muted">Keine Bemerkungen hinterlegt.</p>
          </section>
        </aside>
      </div>
    </template>

    <MemberDeletionDialog
      v-model="showDeletionDialog"
      :member-name="deletionConflict.memberName"
      :transaction-count="deletionConflict.transactionCount"
      :loading="deletionLoading"
      @confirm="handleDeletionStrategy"
      @cancel="showDeletionDialog = false"
    />

    <IdCardPrintDialog v-if="member && showIdCardDialog" v-model:visible="showIdCardDialog" :member="member" />

    <MemberLeaveDialog
      v-if="member"
      v-model="showLeaveDialog"
      :member-name="member.full_name"
      :joined="member.joined"
      :statuses="membersStore.statuses"
      :loading="membersStore.loading"
      @confirm="handleLeave"
    />
  </AppPage>
</template>

<script setup lang="ts">
import { groupNames } from '@/utils/groupNames'
import { noteExcerpt } from '@/utils/noteText'
import AppPage from '@/components/layout/AppPage.vue'
import PageBackLink from '@/components/layout/PageBackLink.vue'
import { telHref } from '@/utils/contactHref'
import ContactLink from '@/components/common/ContactLink.vue'
import { ref, computed, onMounted, reactive, watch } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { useConfirm } from 'primevue/useconfirm'
import { useToast } from 'primevue/usetoast'
import { membersApi } from '@/api/members'
import { useMembersStore } from '@/stores/members'
import { qualificationsApi } from '@/api/qualifications'
import { servicebookApi } from '@/api/servicebook'
import { useAuthStore } from '@/stores/auth'
import { useMemberFieldsStore } from '@/stores/memberFields'
import { extraFieldText, memberDepartmentIds } from '@/utils/extraFields'
import { classifyApiError, getApiErrorMessage } from '@/utils/apiError'
import type { Member, Parent } from '@/types/api'
import type { Event } from '@/types/events'
import type { Qualification } from '@/types/qualifications'
import type { Attendance, AttendanceSummary } from '@/types/servicebook'
import { AttendanceStateLabels, type AttendanceState } from '@/types/servicebook'

const attendanceLabel = (record: Attendance) => AttendanceStateLabels[record.state as AttendanceState] ?? record.state_display
import type { MemberDeletionStrategy } from '@/types/inventory'
import Button from 'primevue/button'
import Tabs from 'primevue/tabs'
import TabList from 'primevue/tablist'
import Tab from 'primevue/tab'
import TabPanels from 'primevue/tabpanels'
import TabPanel from 'primevue/tabpanel'
import Menu from 'primevue/menu'
import PrivateAvatar from '@/components/common/PrivateAvatar.vue'
import AccountLinkCard from '@/components/members/organisms/AccountLinkCard.vue'
import ChangeLogCard from '@/components/members/organisms/ChangeLogCard.vue'
import HealthNotesCard from '@/components/members/organisms/HealthNotesCard.vue'
import ConsentPanel from '@/components/privacy/organisms/ConsentPanel.vue'
import QualificationDuplicatesPanel from '@/components/members/organisms/QualificationDuplicatesPanel.vue'
import StateView, { stateForError } from '@/components/common/StateView.vue'
import { cachedLoader } from '@/utils/responseCache'
import { useMobile } from '@/composables/useMobile'
import WhenVisible from '@/components/common/WhenVisible.vue'
import StatusBadge, { type StatusSeverity } from '@/components/common/StatusBadge.vue'
import MemberStatusBadge from '@/components/members/atoms/MemberStatusBadge.vue'
import EventsManager from '@/components/members/profile/EventsManager.vue'
import AttachmentsManager from '@/components/members/profile/AttachmentsManager.vue'
import QualificationsManager from '@/components/members/profile/QualificationsManager.vue'
import SpecialTasksManager from '@/components/members/profile/SpecialTasksManager.vue'
import MemberEquipmentTab from '@/components/members/profile/MemberEquipmentTab.vue'
import AttendanceTab from '@/components/members/profile/AttendanceTab.vue'
import MemberDeletionDialog from '@/components/members/molecules/MemberDeletionDialog.vue'
import MemberLeaveDialog from '@/components/members/molecules/MemberLeaveDialog.vue'
import IdCardPrintDialog from '@/components/members/organisms/IdCardPrintDialog.vue'
import MembershipTimeline from '@/components/membership/organisms/MembershipTimeline.vue'
import type { LeavePayload } from '@/types/membership'

type SourceState = 'loading' | 'forbidden' | 'offline' | 'error' | null

const router = useRouter()
const { isMobile } = useMobile()
const route = useRoute()
const confirm = useConfirm()
const toast = useToast()
const authStore = useAuthStore()
const membersStore = useMembersStore()
// Account management links the member to the person's own staff account (PORTAL-04).
const canLinkAccounts = computed(() => authStore.hasPerm('users.change_customuser'))
// Reloads the qualification list after duplicates were merged (PORTAL-04.4).
const qualificationsKey = ref(0)

const memberId = Number(route.params.id)
/** What the lists already know opens the page at once: name, status, groups, contacts, address. */
const listRow = membersStore.knownMember(memberId)
const member = ref<Member | null>(listRow)
/** False while only the list row is there: what it lacks is unknown, not empty. */
const complete = ref(false)
const memberFieldsStore = useMemberFieldsStore()
const extraRows = computed(() => {
  if (!member.value || !complete.value) return []
  const values = member.value.extra_fields ?? {}
  return memberFieldsStore.applicableTo(memberDepartmentIds(member.value)).map((definition) => ({
    key: definition.key,
    label: definition.label,
    value: extraFieldText(definition, values[definition.key])
  }))
})
const parents = ref<Parent[]>(listRow?.parents ?? [])
const loading = ref(true)
const loadingParents = ref(false)
const menu = ref()
// "?tab=events" opens a tab directly, e.g. from the feedback sheet of a service (issue #58).
const activeTab = ref(typeof route.query.tab === 'string' ? route.query.tab : 'overview')
watch(() => route.query.tab, (tab) => { if (typeof tab === 'string') activeTab.value = tab })
const notesVisible = ref(false)

const attendances = ref<Attendance[]>([])
const attendanceSummary = ref<AttendanceSummary | null>(null)
const qualifications = ref<Qualification[]>([])
const events = ref<Event[]>([])
const sources = reactive({
  attendance: { enabled: authStore.canAccessModule('view_service'), state: 'loading' as SourceState },
  qualifications: { enabled: authStore.canAccessModule('view_qualification'), state: 'loading' as SourceState },
  events: { enabled: true, state: 'loading' as SourceState },
})

const showDeletionDialog = ref(false)
const showLeaveDialog = ref(false)
// ?ausweis=1 (after taking an application over) opens the card printing right away.
const showIdCardDialog = ref(route.query.ausweis === '1')
const deletionLoading = ref(false)
const deletionConflict = ref({ memberName: '', transactionCount: 0 })

const RECENT_SERVICES = 14

const menuItems = computed(() => [
  {
    label: 'Aktionen',
    items: [
      ...(!member.value?.anonymized_at
        ? [{ label: 'DJF-Ausweis drucken', icon: 'pi pi-id-card', command: () => (showIdCardDialog.value = true) }]
        : []),
      // Guided leave instead of a bare date field; the date starts the anonymization deadline.
      ...(authStore.hasPerm('members.change_member') && !member.value?.anonymized_at
        ? [
            member.value?.left_at
              ? { label: 'Austritt zurücknehmen', icon: 'pi pi-replay', command: () => confirmWithdrawLeave() }
              : { label: 'Austritt erfassen', icon: 'pi pi-sign-out', command: () => openLeaveDialog() }
          ]
        : []),
      ...(authStore.hasPerm('members.anonymize_member') && !member.value?.anonymized_at
        ? [{ label: 'Anonymisieren', icon: 'pi pi-eye-slash', command: () => confirmAnonymize() }]
        : []),
      {
        label: 'Löschen',
        icon: 'pi pi-trash',
        command: () => confirmDelete()
      }
    ]
  }
])

onMounted(async () => {
  memberFieldsStore.ensureLoaded()
  await loadMember()
})

function leaveMissingMember() {
  toast.add({
    severity: 'error',
    summary: 'Fehler',
    detail: 'Mitglied konnte nicht geladen werden',
    life: 8000
  })
  router.push('/members')
}

const fetchMember = cachedLoader({
  name: 'member',
  request: (id: number) => membersApi.get(id),
  apply: (data) => {
    member.value = data
    complete.value = true
  },
  loading,
  refreshFailed: leaveMissingMember,
})

const fetchParents = cachedLoader({
  name: 'memberParents',
  request: (id: number) => membersApi.getParents(id),
  apply: (data) => { parents.value = data },
  loading: loadingParents,
})

/** Every part appears as soon as it is there; none waits for another. */
const loadMember = async () => {
  // The figures at the top of wide screens need all three; on the phone they wait for their place.
  if (!isMobile.value) {
    show('attendance')
    show('events')
  }
  // The head warns of expiring qualifications, also on the phone; the list row usually knows them.
  if (!isMobile.value || !listRow?.qualifications) show('qualifications')
  void loadParents()
  await fetchMember(memberId).catch(leaveMissingMember)
}

const loadParents = () => fetchParents(memberId).catch(() => undefined)

/** Each overview source loads and fails on its own, so one outage never blanks the page. */
async function loadSource(key: keyof typeof sources, load: () => Promise<void>) {
  if (!sources[key].enabled) return
  sources[key].state = 'loading'
  try {
    await load()
    sources[key].state = null
  } catch (error) {
    sources[key].state = stateForError(classifyApiError(error))
  }
}

const fetchAttendance = cachedLoader({
  name: 'memberAttendance',
  request: (id: number) => servicebookApi.attendance.getByMember({ member_id: id, limit: RECENT_SERVICES }),
  apply: (data) => {
    attendances.value = data.attendances
    attendanceSummary.value = data.summary
  },
})
const loadAttendance = () => loadSource('attendance', () => fetchAttendance(memberId))

const fetchQualifications = cachedLoader({
  name: 'qualifications',
  request: (params: { member: number; page_size: number }) => qualificationsApi.list(params),
  apply: (data) => { qualifications.value = data.results },
})
const loadQualifications = () => loadSource('qualifications', () => fetchQualifications({ member: memberId, page_size: 50 }))

const fetchEvents = cachedLoader({
  name: 'memberEvents',
  request: (id: number) => membersApi.getEvents(id),
  apply: (data) => { events.value = [...data].sort((a, b) => b.datetime.localeCompare(a.datetime)) },
})
const loadEvents = () => loadSource('events', () => fetchEvents(memberId))

/** Asks for a part of the overview the first time it is needed. */
const asked = new Set<keyof typeof sources>()
function show(part: keyof typeof sources) {
  if (asked.has(part)) return
  asked.add(part)
  void { attendance: loadAttendance, qualifications: loadQualifications, events: loadEvents }[part]()
}

const initials = computed(() => {
  if (!member.value) return ''
  return `${member.value.name?.[0] ?? ''}${member.value.lastname?.[0] ?? ''}`.toUpperCase()
})

const address = computed(() => {
  if (!member.value) return ''
  const city = [member.value.zip_code, member.value.city].filter(Boolean).join(' ')
  return [member.value.street, city].filter(Boolean).join(', ')
})

const reachableNumber = (parent: Parent) => parent.mobile || parent.phone || ''

const primaryContact = computed(() => {
  const parent = parents.value.find((p) => reachableNumber(p))
  return parent ? { parent, phone: reachableNumber(parent) } : null
})

const primaryEmail = computed(() => parents.value.find((p) => p.email)?.email ?? member.value?.email ?? '')

/** Oldest first, so the strip reads left to right like a timeline. */
const recentAttendance = computed(() => [...attendances.value]
  .sort((a, b) => a.service_date.localeCompare(b.service_date))
  .slice(-RECENT_SERVICES))

const attendanceCounts = computed(() => {
  const counts = { A: 0, E: 0, F: 0 }
  for (const record of recentAttendance.value) {
    if (record.state) counts[record.state] += 1
  }
  return counts
})

const attendanceSummaryText = computed(() => {
  const { A, E, F } = attendanceCounts.value
  return `Letzte ${recentAttendance.value.length} Dienste: ${A} anwesend · ${E} entschuldigt · ${F} gefehlt`
})

/** Name of the type; from the list row until the qualifications themselves are there. */
const expiringQualification = computed(() => (sources.qualifications.state
  ? listRow?.qualifications?.find((q) => q.held && q.state === 'expiring')?.name
  : qualifications.value.find((q) => q.expires_soon && !q.is_expired)?.type_name))

const facts = computed(() => {
  const list: { tab: string; label: string; value: string; note: string; severity: StatusSeverity }[] = []
  if (sources.attendance.enabled && !sources.attendance.state && recentAttendance.value.length) {
    const { A } = attendanceCounts.value
    const total = recentAttendance.value.length
    const rate = Math.round((A / total) * 100)
    list.push({
      tab: 'attendance',
      label: 'Teilnahme',
      value: `${rate} %`,
      note: `${A} von ${total} Diensten`,
      severity: rate >= 75 ? 'success' : rate >= 50 ? 'warning' : 'danger',
    })
  }
  if (sources.qualifications.enabled && !sources.qualifications.state) {
    const expired = qualifications.value.filter((q) => q.is_expired).length
    const soon = qualifications.value.filter((q) => q.expires_soon && !q.is_expired).length
    list.push({
      tab: 'qualifications',
      label: 'Qualifikationen',
      value: String(qualifications.value.length),
      note: expired ? `${expired} abgelaufen` : soon ? `${soon} läuft bald ab` : 'alle gültig',
      severity: expired ? 'danger' : soon ? 'warning' : 'success',
    })
  }
  if (!sources.events.state) {
    list.push({
      tab: 'events',
      label: 'Einträge',
      value: String(events.value.length),
      note: events.value[0] ? `zuletzt ${formatDate(events.value[0].datetime)}` : 'noch keine',
      severity: 'neutral',
    })
  }
  return list
})

const tabs = computed(() => [
  { value: 'overview', label: 'Übersicht' },
  { value: 'qualifications', label: 'Qualifikationen', count: sources.qualifications.state ? 0 : qualifications.value.length },
  { value: 'specialtasks', label: 'Sonderaufgaben' },
  { value: 'events', label: 'Einträge', count: sources.events.state ? 0 : events.value.length },
  { value: 'membership', label: 'Mitgliedschaft' },
  { value: 'attendance', label: 'Anwesenheit' },
  { value: 'equipment', label: 'Ausrüstung' },
  { value: 'attachments', label: 'Anhänge' },
])

function qualificationStatus(qualification: Qualification): { label: string; severity: StatusSeverity } {
  if (qualification.is_expired) return { label: 'Abgelaufen', severity: 'danger' }
  if (qualification.expires_soon && qualification.date_expires) return { label: `Läuft am ${formatDate(qualification.date_expires)} ab`, severity: 'warning' }
  return { label: 'Gültig', severity: 'success' }
}

function qualificationMeta(qualification: Qualification) {
  const acquired = `Erworben ${formatDate(qualification.date_acquired)}`
  return qualification.date_expires ? `${acquired} · gültig bis ${formatDate(qualification.date_expires)}` : `${acquired} · unbefristet`
}

function attendanceIcon(state: Attendance['state']) {
  if (state === 'A') return 'pi pi-check'
  if (state === 'E') return 'pi pi-clock'
  if (state === 'F') return 'pi pi-times'
  return 'pi pi-minus'
}

const formatDate = (dateString: string | null) => {
  if (!dateString) return '–'
  const date = new Date(dateString)
  return date.toLocaleDateString('de-DE', {
    year: 'numeric',
    month: '2-digit',
    day: '2-digit'
  })
}

const formatDay = (dateString: string) => new Date(dateString).toLocaleDateString('de-DE', { day: '2-digit', month: '2-digit' })

const navigateToEdit = () => {
  router.push(`/members/${memberId}/edit`)
}

const toggleMenu = (event: MouseEvent) => {
  menu.value.toggle(event)
}

const confirmDelete = () => {
  // Identify parents that would become childless after this deletion
  const orphanedParents = parents.value.filter(
    (p) => p.children.length === 1 && p.children[0] === memberId
  )

  confirm.require({
    message: orphanedParents.length
      ? `Möchten Sie ${member.value?.full_name} endgültig löschen? Elternteile ohne weiteres Kind werden mitgelöscht: ${orphanedParents.map((p) => p.full_name).join(', ')}.`
      : `Möchten Sie ${member.value?.full_name} endgültig löschen?`,
    header: 'Löschen bestätigen',
    icon: 'pi pi-exclamation-triangle',
    acceptLabel: 'Ja, löschen',
    rejectLabel: 'Abbrechen',
    acceptClass: 'p-button-danger',
    accept: async () => {
      try {
        await membersApi.delete(memberId)
        toast.add({
          severity: 'success',
          summary: 'Erfolg',
          detail: 'Mitglied wurde gelöscht',
          life: 3000
        })
        router.push('/members')
      } catch (err: unknown) {
        const axiosErr = err as { response?: { status?: number; data?: { transaction_count?: number; member_name?: string } } }
        if (axiosErr.response?.status === 409 && axiosErr.response.data?.transaction_count !== undefined) {
          deletionConflict.value = {
            memberName: axiosErr.response.data.member_name ?? member.value?.full_name ?? '',
            transactionCount: axiosErr.response.data.transaction_count,
          }
          showDeletionDialog.value = true
        } else {
          toast.add({
            severity: 'error',
            summary: 'Fehler',
            detail: getApiErrorMessage(err, 'Mitglied konnte nicht gelöscht werden'),
            life: 8000
          })
        }
      }
    }
  })
}

const membershipKey = ref(0)

async function openLeaveDialog() {
  if (!membersStore.statuses.length) await membersStore.fetchStatuses()
  showLeaveDialog.value = true
}

async function handleLeave(payload: LeavePayload & { left_at: string }) {
  try {
    member.value = await membersStore.recordLeave(memberId, payload)
    showLeaveDialog.value = false
    membershipKey.value++
    const due = member.value.anonymize_due ? ` Anonymisierung am ${formatDate(member.value.anonymize_due)}.` : ''
    toast.add({ severity: 'success', summary: 'Austritt erfasst', detail: `Ausgetreten am ${formatDate(payload.left_at)}.${due}`, life: 5000 })
  } catch {
    toast.add({ severity: 'error', summary: 'Fehler', detail: membersStore.error ?? 'Austritt konnte nicht gespeichert werden', life: 8000 })
  }
}

const confirmWithdrawLeave = () => {
  confirm.require({
    message: `Der Austritt von ${member.value?.full_name} wird zurückgenommen. Die geplante Anonymisierung entfällt. Einen geänderten Status bitte bei Bedarf unter „Bearbeiten“ zurücksetzen.`,
    header: 'Austritt zurücknehmen',
    icon: 'pi pi-replay',
    acceptLabel: 'Zurücknehmen',
    rejectLabel: 'Abbrechen',
    accept: async () => {
      try {
        member.value = await membersStore.recordLeave(memberId, { left_at: null })
        membershipKey.value++
        toast.add({ severity: 'success', summary: 'Austritt zurückgenommen', life: 3000 })
      } catch {
        toast.add({ severity: 'error', summary: 'Fehler', detail: membersStore.error ?? 'Austritt konnte nicht zurückgenommen werden', life: 8000 })
      }
    }
  })
}

// DSGVO: identity goes, statistics (gender, birth year, joined/left, attendance) stay.
const confirmAnonymize = () => {
  confirm.require({
    message: `${member.value?.full_name} wird anonymisiert: Name, Kontaktdaten, Bemerkungen, Bild, Anhänge, Verlaufseinträge und Einwilligungen werden gelöscht, Elternteile ohne weiteres Kind ebenfalls. Erhalten bleiben Geschlecht, Jahrgang, Ein- und Austritt, Abteilung, Anwesenheit und Qualifikationen. Das lässt sich nicht rückgängig machen.`,
    header: 'Mitglied anonymisieren',
    icon: 'pi pi-exclamation-triangle',
    acceptLabel: 'Anonymisieren',
    rejectLabel: 'Abbrechen',
    acceptClass: 'p-button-danger',
    accept: async () => {
      try {
        member.value = await membersStore.anonymizeMember(memberId)
        toast.add({ severity: 'success', summary: 'Anonymisiert', detail: 'Personenbezogene Daten wurden entfernt', life: 3000 })
      } catch {
        toast.add({ severity: 'error', summary: 'Fehler', detail: membersStore.error ?? 'Anonymisieren fehlgeschlagen', life: 8000 })
      }
    }
  })
}

async function handleDeletionStrategy(strategy: MemberDeletionStrategy) {
  deletionLoading.value = true
  try {
    await membersApi.deleteWithStrategy(memberId, strategy)
    showDeletionDialog.value = false
    toast.add({ severity: 'success', summary: 'Erfolg', detail: 'Mitglied wurde gelöscht', life: 3000 })
    router.push('/members')
  } catch (error) {
    toast.add({ severity: 'error', summary: 'Fehler', detail: getApiErrorMessage(error, 'Mitglied konnte nicht gelöscht werden'), life: 8000 })
  } finally {
    deletionLoading.value = false
  }
}
</script>

<style scoped>
/* The back link belongs to the profile card below it, like the eyebrow of a page header. */
.page-back {
  align-self: flex-start;
  margin-bottom: calc(-1 * var(--jf-space-2));
}

.detail-card {
  background: var(--jf-color-card);
  border: 1px solid var(--jf-color-border);
  border-radius: var(--jf-radius-lg);
  box-shadow: var(--jf-shadow-sm);
}

/* Keeps the place of the health card until the server says whether anything is stored. */
.health-room {
  min-height: 8rem;
}

.profile-head {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--jf-space-2) var(--jf-space-3);
  padding: var(--jf-space-3);
}

.profile-head__avatar {
  flex: none;
  width: 72px;
  height: 72px;
  background: var(--surface-hover);
  color: var(--p-surface-700);
  font-size: 1.5rem;
  font-weight: var(--jf-weight-bold);
}

.app-dark .profile-head__avatar {
  color: var(--p-surface-200);
}

.profile-head__info {
  flex: 1 1 320px;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: var(--jf-space-1);
}

.profile-head__title {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--jf-space-1) var(--jf-space-1-5);
}

.profile-head__title h1 {
  margin: 0;
  font-size: var(--jf-text-2xl);
  line-height: 1.2;
  letter-spacing: -0.015em;
}

.profile-head__meta {
  display: flex;
  flex-wrap: wrap;
  gap: var(--jf-space-0-5) var(--jf-space-3);
  margin: 0;
  padding: 0;
  list-style: none;
  font-size: var(--jf-text-sm);
  color: var(--jf-color-text-muted);
}

.profile-head__meta li {
  display: inline-flex;
  align-items: center;
  gap: var(--jf-space-1);
}

.profile-head__actions {
  display: flex;
  gap: var(--jf-space-1);
}

.profile-head__quick,
.profile-head__mobile-only {
  display: none;
}

.quick-action {
  flex: 1;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: var(--jf-space-1);
  min-height: 48px;
  padding: 0 var(--jf-space-2);
  border: 1px solid var(--p-surface-300);
  border-radius: var(--jf-radius-md);
  background: var(--jf-color-card);
  color: var(--jf-color-text);
  font-weight: var(--jf-weight-semibold);
  text-decoration: none;
}

.quick-action--primary {
  border-color: var(--jf-color-primary);
  background: var(--jf-color-primary);
  color: var(--jf-color-on-primary);
}

.facts {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
  gap: var(--jf-space-2);
}

.fact {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 2px;
  padding: var(--jf-space-2);
  font: inherit;
  color: var(--jf-color-text);
  text-align: left;
  cursor: pointer;
  transition: border-color var(--jf-duration), box-shadow var(--jf-duration);
}

.fact:hover {
  border-color: var(--p-surface-300);
  box-shadow: var(--jf-shadow-md);
}

.fact__label {
  font-size: 0.8125rem;
  font-weight: var(--jf-weight-medium);
  color: var(--jf-color-text-muted);
}

.fact__value {
  margin-bottom: var(--jf-space-0-5);
  font-size: 1.5rem;
  font-weight: var(--jf-weight-bold);
  line-height: 1.2;
}

.detail-columns {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-start;
  gap: var(--jf-space-3);
}

.detail-main {
  flex: 2 1 520px;
  display: flex;
  flex-direction: column;
  gap: var(--jf-space-3);
  min-width: 0;
}

.detail-tabs {
  min-width: 0;
  overflow: hidden;
}

.detail-tabs :deep(.p-tablist) {
  padding: 0 var(--jf-space-1-5);
  border-bottom: 1px solid var(--jf-color-border);
}

.detail-tabs :deep(.p-tablist-tab-list),
.detail-tabs :deep(.p-tablist-content),
.detail-tabs :deep(.p-tab) {
  background: transparent;
  border-color: transparent;
}

.detail-tabs :deep(.p-tab) {
  display: inline-flex;
  align-items: center;
  gap: var(--jf-space-1);
  min-height: var(--jf-touch-target);
  padding: 0 var(--jf-space-2);
  font-size: var(--jf-text-sm);
  font-weight: var(--jf-weight-semibold);
  white-space: nowrap;
}

.detail-tabs :deep(.p-tabpanels) {
  padding: var(--jf-space-3);
  background: transparent;
}

.tab-count {
  display: inline-grid;
  place-items: center;
  min-width: 20px;
  height: 20px;
  padding: 0 6px;
  border-radius: 999px;
  background: var(--surface-hover);
  color: var(--jf-color-text);
  font-size: var(--jf-text-xs);
}

.overview {
  display: flex;
  flex-direction: column;
  gap: var(--jf-space-3);
}

.overview-block {
  display: flex;
  flex-direction: column;
  gap: var(--jf-space-1-5);
}

.overview-block__header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--jf-space-2);
}

.overview-block h2,
.aside-card h2 {
  margin: 0;
  font-size: var(--jf-text-lg);
  font-weight: var(--jf-weight-semibold);
}

.text-link {
  display: inline-flex;
  align-items: center;
  min-height: var(--jf-touch-target);
  padding: 0;
  border: 0;
  background: none;
  font: inherit;
  font-size: var(--jf-text-sm);
  font-weight: var(--jf-weight-semibold);
  color: var(--jf-color-primary);
  text-decoration: none;
  cursor: pointer;
}

.muted {
  margin: 0;
  font-size: 0.8125rem;
  color: var(--jf-color-text-muted);
}

.compact-state {
  padding: var(--jf-space-2);
}

.attendance-strip {
  display: flex;
  align-items: flex-end;
  gap: 6px;
  margin: 0;
  padding: 0;
  list-style: none;
}

.attendance-mark {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: var(--jf-space-0-5);
  font-size: 0.6875rem;
  color: var(--jf-color-text-muted);
}

.attendance-mark__box {
  display: grid;
  place-items: center;
  width: 100%;
  max-width: 32px;
  height: 32px;
  border-radius: 6px;
  background: var(--mark-bg, var(--surface-hover));
  color: var(--mark-fg, var(--jf-color-text-muted));
  font-size: 0.75rem;
}

.attendance-mark--A { --mark-bg: var(--p-green-100); --mark-fg: var(--p-green-800); }
.attendance-mark--E { --mark-bg: var(--p-amber-100); --mark-fg: var(--p-amber-800); }
.attendance-mark--F { --mark-bg: var(--p-red-100); --mark-fg: var(--p-red-800); }
.app-dark .attendance-mark--A { --mark-bg: color-mix(in srgb, var(--p-green-400), transparent 84%); --mark-fg: var(--p-green-300); }
.app-dark .attendance-mark--E { --mark-bg: color-mix(in srgb, var(--p-amber-400), transparent 84%); --mark-fg: var(--p-amber-300); }
.app-dark .attendance-mark--F { --mark-bg: color-mix(in srgb, var(--p-red-400), transparent 84%); --mark-fg: var(--p-red-300); }

.row-list {
  display: flex;
  flex-direction: column;
  margin: 0;
  padding: 0;
  list-style: none;
}

.row-list__item {
  display: flex;
  align-items: center;
  gap: var(--jf-space-1-5);
  padding: var(--jf-space-1-5) 0;
  border-top: 1px solid var(--jf-color-border);
}

.row-list__item--dated {
  align-items: flex-start;
  font-size: var(--jf-text-sm);
}

.row-list__date {
  flex: none;
  width: 84px;
  color: var(--jf-color-text-muted);
}

.row-list__text {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
}

.row-list__title {
  font-weight: var(--jf-weight-semibold);
}

.row-list__meta {
  font-size: 0.8125rem;
  color: var(--jf-color-text-muted);
}

.detail-aside {
  flex: 1 1 320px;
  max-width: 420px;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: var(--jf-space-3);
}

.aside-card {
  display: flex;
  flex-direction: column;
  gap: var(--jf-space-1-5);
  padding: var(--jf-space-3);
}

.aside-card__title {
  display: flex;
  align-items: center;
  gap: var(--jf-space-1);
}

.aside-card__title i {
  color: var(--jf-color-text-muted);
}

.aside-card__button {
  align-self: flex-start;
}

.contact-list {
  display: flex;
  flex-direction: column;
  gap: var(--jf-space-1);
  margin: 0;
  padding: 0;
  list-style: none;
}

.contact {
  display: flex;
  align-items: center;
  gap: var(--jf-space-1-5);
  padding: var(--jf-space-1-5);
  border: 1px solid var(--jf-color-border);
  border-radius: var(--jf-radius-md);
}

.contact__text {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  line-height: 1.3;
}

.contact__name {
  font-weight: var(--jf-weight-semibold);
}

.contact__meta {
  font-size: 0.8125rem;
  color: var(--jf-color-text-muted);
}

.contact__action {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: var(--jf-space-1);
  min-height: var(--jf-touch-target);
  padding: 0 var(--jf-space-2);
  border: 1px solid var(--p-surface-300);
  border-radius: var(--jf-radius-md);
  background: var(--jf-color-card);
  color: var(--jf-color-text);
  font-size: var(--jf-text-sm);
  font-weight: var(--jf-weight-semibold);
  text-decoration: none;
  white-space: nowrap;
}

.contact__action--call {
  border-color: var(--jf-color-primary);
  background: var(--jf-color-primary);
  color: var(--jf-color-on-primary);
}

.kv {
  display: grid;
  grid-template-columns: minmax(100px, auto) 1fr;
  gap: 10px var(--jf-space-2);
  margin: 0;
  font-size: var(--jf-text-sm);
}

.kv dt {
  color: var(--jf-color-text-muted);
}

.kv dd {
  margin: 0;
  font-weight: var(--jf-weight-medium);
  overflow-wrap: anywhere;
}

.kv a {
  color: var(--jf-color-primary);
}

.kv__flag {
  display: flex;
  align-items: center;
  gap: var(--jf-space-1);
}

.kv__flag--yes { color: var(--p-green-700); }
.kv__flag--no { color: var(--jf-color-text-muted); }
.app-dark .kv__flag--yes { color: var(--p-green-300); }

.notes {
  margin: 0;
  white-space: pre-wrap;
  font-size: var(--jf-text-sm);
}

.visually-hidden {
  position: absolute;
  width: 1px;
  height: 1px;
  overflow: hidden;
  clip: rect(0 0 0 0);
  white-space: nowrap;
}

@media (max-width: 767px) {

  .profile-head {
    align-items: flex-start;
    padding: var(--jf-space-2);
    gap: var(--jf-space-1-5);
  }

  .profile-head__meta .profile-head__extra {
    display: none;
  }

  .profile-head__meta {
    gap: var(--jf-space-0-5) var(--jf-space-2);
  }

  .profile-head__avatar {
    width: 56px;
    height: 56px;
    font-size: 1.25rem;
  }

  .profile-head__info {
    flex: 1 1 0;
  }

  .profile-head__title h1 {
    font-size: var(--jf-text-xl);
  }

  .profile-head__actions {
    gap: 0;
  }

  .profile-head__actions :deep(.p-button:not(.p-button-icon-only)) {
    width: var(--jf-touch-target);
    padding: 0;
  }

  .profile-head__actions :deep(.p-button:not(.p-button-icon-only) .p-button-label) {
    position: absolute;
    width: 1px;
    height: 1px;
    overflow: hidden;
    clip: rect(0 0 0 0);
  }

  .profile-head__quick {
    display: flex;
    flex: 1 1 100%;
    gap: var(--jf-space-1);
  }

  .quick-action {
    white-space: nowrap;
  }

  .quick-action--primary {
    flex: 2;
  }

  .attendance-strip {
    gap: 3px;
  }

  .attendance-mark__day {
    display: none;
  }

  .profile-head__mobile-only {
    display: inline-flex;
  }

  .facts {
    display: none;
  }

  .detail-tabs :deep(.p-tablist) {
    padding: var(--jf-space-1);
    border-bottom: 0;
  }

  .detail-tabs :deep(.p-tablist-active-bar) {
    display: none;
  }

  .detail-tabs :deep(.p-tab) {
    min-height: 40px;
    margin-right: var(--jf-space-1);
    border: 1px solid var(--p-surface-300);
    border-radius: 999px;
  }

  .detail-tabs :deep(.p-tab.p-tab-active) {
    border-color: var(--jf-color-text);
    background: var(--jf-color-text);
    color: var(--jf-color-card);
  }

  .detail-tabs :deep(.p-tabpanels) {
    padding: var(--jf-space-2);
  }

  .detail-aside {
    max-width: none;
    gap: var(--jf-space-1-5);
  }

  .aside-card {
    padding: var(--jf-space-2);
  }
}
</style>

<script setup lang="ts">
/**
 * Title, place and time, further actions and the switch Ablauf | Teilnahme of an exercise.
 * Used by the participants (all devices) and the plan on the phone; the planner on the
 * computer has its own header with the editing tools and the same switch.
 */
import { computed, ref, toRef } from 'vue'
import { useRouter } from 'vue-router'
import Button from 'primevue/button'
import Menu from 'primevue/menu'
import type { MenuItem } from 'primevue/menuitem'
import ActionSheet, { type SheetAction } from '@/components/common/ActionSheet.vue'
import RestrictedBadge from '@/components/common/RestrictedBadge.vue'
import WorkspaceHeader from '@/components/common/WorkspaceHeader.vue'
import { useAccidentReporting } from '@/composables/useAccidentReporting'
import { useMobile } from '@/composables/useMobile'
import { useTrainingSessionDelete } from '@/composables/useTrainingSessionDelete'
import type { TrainingSessionDetail } from '@/types/training'
import { formatDay, formatTimeRange } from '@/utils/portalSessions'
import TrainingStatusBadge from '../atoms/TrainingStatusBadge.vue'
import SessionCopyDialog from '../molecules/SessionCopyDialog.vue'
import TrainingViewSwitch, { type TrainingView } from '../molecules/TrainingViewSwitch.vue'

const props = defineProps<{ sessionId: number, session: TrainingSessionDetail | null, view: TrainingView }>()
const emit = defineEmits<{ deleted: [] }>()

const router = useRouter()
const { isMobile } = useMobile()
const { mayReportAccident } = useAccidentReporting()
const { confirmDelete } = useTrainingSessionDelete(toRef(props, 'session'), () => emit('deleted'))

const when = computed(() => {
  const s = props.session
  if (!s) return ''
  const time = formatTimeRange(s.start_time, s.end_time)
  return [formatDay(s.date), time && `${time} Uhr`].filter(Boolean).join(' · ')
})

const showCopy = ref(false)
const sheetOpen = ref(false)
const menu = ref<InstanceType<typeof Menu> | null>(null)

const actions = computed<SheetAction[]>(() => {
  const s = props.session
  if (!s) return []
  const go = (name: string, query?: Record<string, string>) => () => { void router.push({ name, params: { id: s.id }, query }) }
  const list: SheetAction[] = []
  if ((s.status === 'published' || s.status === 'completed') && s.blocks?.length) list.push({ key: 'run', label: 'Durchführen', icon: 'pi pi-play', command: go('training-run') })
  if (s.can_manage_plan) list.push({ key: 'edit', label: 'Plan bearbeiten', icon: 'pi pi-pencil', command: go('training-planner', { edit: '1' }) })
  list.push({ key: 'handout', label: 'Handout', icon: 'pi pi-file-pdf', command: go('training-handout') })
  if (s.linked_service_id) list.push({ key: 'service', label: 'Dienst im Dienstbuch', icon: 'pi pi-book', command: () => { void router.push(`/servicebook/${s.linked_service_id}`) } })
  if (s.linked_service_id && s.awards_type) list.push({ key: 'awards', label: 'Lehrgangsergebnis erfassen', icon: 'pi pi-crown', command: () => { void router.push({ name: 'qualification-bulk', query: { dienst: String(s.linked_service_id) } }) } })
  if (mayReportAccident.value) list.push({ key: 'accident', label: 'Unfall melden', icon: 'pi pi-heart', command: () => { void router.push({ name: 'accident-new', query: { dienst: String(s.id) } }) } })
  if (s.can_manage_plan) {
    list.push({ key: 'copy', label: 'Auf anderes Datum kopieren', icon: 'pi pi-copy', command: () => { showCopy.value = true } })
    list.push({ key: 'delete', label: 'Übung löschen', icon: 'pi pi-trash', danger: true, command: confirmDelete })
  }
  return list
})
const menuItems = computed<MenuItem[]>(() => actions.value.map(({ label, icon, command }) => ({ label, icon, command })))

const backTo = computed(() => (props.session?.date ? { path: '/training', query: { month: props.session.date.slice(0, 7) } } : '/training'))

function onCopied(copy: TrainingSessionDetail) {
  void router.push({ name: 'training-planner', params: { id: copy.id } })
}
</script>

<template>
  <template v-if="isMobile">
    <header class="session-head">
      <div class="session-head__top">
        <router-link :to="backTo" class="session-head__back"><i class="pi pi-arrow-left" aria-hidden="true"></i>Ausbildung</router-link>
        <Button icon="pi pi-ellipsis-v" severity="secondary" text aria-label="Weitere Aktionen" aria-haspopup="dialog" :disabled="!session" @click="sheetOpen = true" />
      </div>
      <h1>{{ session?.title ?? 'Übung' }}</h1>
      <p v-if="session">{{ [when, session.location].filter(Boolean).join(' · ') }}</p>
      <div v-if="session && (session.status !== 'published' || session.restricted)" class="session-head__badges">
        <TrainingStatusBadge :status="session.status" />
        <RestrictedBadge v-if="session.restricted" />
      </div>
    </header>
    <div class="session-switch"><TrainingViewSwitch :session-id="sessionId" :view="view" /></div>
    <ActionSheet v-model:visible="sheetOpen" title="Weitere Aktionen" :actions="actions" />
  </template>
  <WorkspaceHeader v-else :title="session?.title ?? 'Übung'" :back-to="backTo" back-label="Ausbildung" :eyebrow="when || undefined">
    <template v-if="session" #meta>
      <TrainingStatusBadge :status="session.status" />
      <RestrictedBadge v-if="session.restricted" />
      <span v-if="session.location">{{ session.location }}</span>
    </template>
    <template #switch><TrainingViewSwitch :session-id="sessionId" :view="view" /></template>
    <template #actions>
      <Button icon="pi pi-ellipsis-v" severity="secondary" text aria-label="Weitere Aktionen" aria-haspopup="menu" aria-controls="session-more-actions" :disabled="!session" @click="menu?.toggle($event)" />
      <Menu id="session-more-actions" ref="menu" :model="menuItems" popup />
    </template>
  </WorkspaceHeader>
  <SessionCopyDialog v-if="session" v-model:visible="showCopy" mode="copy" :session="session" @copied="onCopied" />
</template>

<style scoped>
.session-head { padding: var(--jf-space-0-5) var(--jf-space-1) var(--jf-space-1) var(--jf-space-2); }
.session-head__top { display: flex; align-items: center; justify-content: space-between; }
.session-head__top :deep(.p-button) { width: var(--jf-touch-target); height: var(--jf-touch-target); }
.session-head__back { display: inline-flex; align-items: center; gap: var(--jf-space-1); min-height: var(--jf-touch-target); color: var(--jf-color-primary); font-weight: var(--jf-weight-semibold); text-decoration: none; }
.session-head h1 { margin: 0; font-size: var(--jf-text-xl); line-height: var(--jf-leading-tight); overflow-wrap: anywhere; }
.session-head p { margin: var(--jf-space-0-5) 0 0; color: var(--jf-color-text-muted); }
.session-head__badges { display: flex; flex-wrap: wrap; gap: var(--jf-space-1); margin-top: var(--jf-space-1); }
/* Below the fixed bar at the top of the app. */
.session-switch { position: sticky; top: var(--mobile-bar-height, 0px); z-index: 5; padding: var(--jf-space-1) var(--jf-space-2); background: var(--jf-color-ground); }
</style>

<template>
  <div class="board">
    <p v-if="store.loading && !board" role="status"><i class="pi pi-spin pi-spinner" aria-hidden="true"></i> Zuteilung wird geladen …</p>
    <div v-else-if="!board" role="alert">
      <p>{{ store.error ?? 'Die Zuteilung ist nicht verfügbar.' }}</p>
      <Button label="Erneut laden" severity="secondary" @click="store.load(sessionId)" />
    </div>
    <template v-else>
      <div v-if="store.conflict" class="board__conflict" role="alert">
        <p><i class="pi pi-exclamation-triangle" aria-hidden="true"></i>{{ ASSIGNMENT_STALE }} Dein Entwurf bleibt erhalten.</p>
        <div class="board__row">
          <Button label="Meinen Entwurf auf neuen Stand übertragen" severity="secondary" @click="store.keepDraftOnServerVersion()" />
          <Button label="Neuen Stand laden und Entwurf verwerfen" severity="secondary" text @click="store.useServerVersion()" />
        </div>
      </div>
      <div v-else-if="store.error" class="board__conflict board__conflict--error" role="alert">
        <p><i class="pi pi-exclamation-circle" aria-hidden="true"></i>{{ store.error }}</p>
        <ul v-if="store.reasons.length"><li v-for="r in store.reasons" :key="r">{{ r }}</li></ul>
        <div v-if="store.dirty" class="board__row"><Button label="Erneut speichern" severity="secondary" :loading="store.saving" @click="store.save()" /></div>
      </div>
      <p class="sr-only" role="status" aria-live="polite">{{ store.notice }}</p>

      <p v-if="staffingRows.length" class="board__staffing">
        <StatusBadge :label="staffingText" :severity="staffingMet ? 'success' : 'warning'" :icon="staffingMet ? 'pi pi-check-circle' : 'pi pi-exclamation-triangle'" />
      </p>
      <SegmentedControl v-if="isMobile" v-model="tab" :options="tabs" label="Anzeigen" />

      <div class="board__columns">
        <section
          v-if="!isMobile || tab === 'people'"
          class="board__applicants"
          aria-labelledby="board-applicants-title"
          :class="{ 'board__zone--over': overTarget === 'pool' }"
          @dragover.prevent="overTarget = 'pool'"
          @dragleave="overTarget = null"
          @drop.prevent="onDrop(null)"
        >
          <h3 id="board-applicants-title" class="board__title">Bewerbungen ({{ store.unassigned.length }})</h3>
          <div class="board__filters">
            <label for="board-sort">Sortieren</label>
            <select id="board-sort" v-model="store.sort" class="board__input">
              <option v-for="option in SORTS" :key="option.value" :value="option.value">{{ option.label }}</option>
            </select>
            <label for="board-filter">Passend für</label>
            <select id="board-filter" v-model="store.onlyFor" class="board__input">
              <option value="all">alle Positionen</option>
              <option v-for="slot in board.slots" :key="slot.id" :value="slot.id">{{ slot.label }}</option>
            </select>
          </div>
          <p v-if="!store.unassigned.length" class="board__muted">Keine offenen Bewerbungen in dieser Ansicht.</p>
          <ul class="board__list">
            <li v-for="person in store.unassigned" :key="person.member_id">
              <ApplicantCard
                :person="person"
                :wish="person.preferred_slot ? slotLabel(person.preferred_slot) : null"
                :fit="fitText(person)"
                :targets="targetOptions(person)"
                :selected="selected === person.member_id"
                :can-manage="!!canManage"
                :dragging="dragging === person.member_id"
                @select="toggle(person.member_id)"
                @assign="target => assign(person.member_id, target)"
                @dragstart="onDragStart(person, $event)"
                @dragend="onDragEnd"
              />
            </li>
          </ul>
        </section>

        <section v-if="!isMobile || tab === 'slots'" class="board__slots" aria-label="Positionen">
          <div
            v-for="zone in zones"
            :key="String(zone.target)"
            class="zone"
            :class="{ 'zone--over': overTarget === zone.target, 'zone--blocked': blockFor(zone.target), 'zone--short': zone.short }"
            @dragover.prevent="overTarget = zone.target"
            @dragleave="overTarget = null"
            @drop.prevent="onDrop(zone.target)"
          >
            <div class="zone__head">
              <h3 class="board__title">{{ zone.label }}</h3>
              <span class="zone__count">{{ zone.count }} von {{ zone.max }}<template v-if="zone.min"> · mind. {{ zone.min }}</template></span>
            </div>
            <p v-if="zone.short" class="zone__short"><i class="pi pi-exclamation-triangle" aria-hidden="true"></i> Es {{ zone.min - zone.count === 1 ? 'fehlt' : 'fehlen' }} {{ zone.min - zone.count }}</p>
            <ul class="zone__people">
              <li v-for="person in store.inTarget(zone.target)" :key="person.member_id" :class="{ 'zone__person--selected': selected === person.member_id }" :draggable="canManage" @dragstart="onDragStart(person, $event)" @dragend="onDragEnd">
                <component :is="canManage ? 'button' : 'span'" :type="canManage ? 'button' : undefined" class="zone__name" :aria-pressed="canManage ? selected === person.member_id : undefined" :title="canManage ? 'Auf eine andere Position umsetzen' : undefined" @click="canManage && toggle(person.member_id)">
                  {{ person.name }} {{ person.lastname }}
                  <i v-if="person.preferred_slot === zone.target" class="pi pi-star" aria-label="Wunschposition" role="img"></i>
                  <span v-if="person.conflict" class="zone__short">Voraussetzung nicht mehr erfüllt</span>
                </component>
                <Button v-if="canManage" icon="pi pi-times" severity="secondary" text :aria-label="`${person.name} ${person.lastname} zurück zu den Bewerbungen`" @click="assign(person.member_id, null)" />
              </li>
            </ul>
            <template v-if="canManage">
              <template v-if="active && store.draft[active.member_id] !== zone.target">
                <p v-if="blockFor(zone.target)" class="board__muted"><i class="pi pi-ban" aria-hidden="true"></i> {{ blockFor(zone.target) }}</p>
                <button v-else type="button" class="zone__fill zone__fill--target" @click="assign(active.member_id, zone.target)"><i class="pi pi-plus" aria-hidden="true"></i>{{ active.name }} {{ active.lastname }} hier zuteilen</button>
              </template>
              <button v-else-if="!active && zone.count < zone.max" type="button" class="zone__fill" @click="picking = zone.target"><i class="pi pi-plus" aria-hidden="true"></i>{{ zone.max - zone.count === 1 ? 'Platz besetzen' : `${zone.max - zone.count} Plätze besetzen` }}<span class="sr-only">: {{ zone.label }}</span></button>
            </template>
          </div>
        </section>
      </div>

      <div v-if="canManage" class="board__publish">
        <span role="status">{{ stateText }}</span>
        <Button v-if="store.unpublished || !board.published_at" label="Zuteilung veröffentlichen" icon="pi pi-send" :disabled="!!store.conflict || publishing" @click="publishOpen = true" />
      </div>
    </template>

    <PositionPicker :target="picking" :label="pickingZone?.label ?? ''" :free="pickingZone ? pickingZone.max - pickingZone.count : 0" :candidates="candidates" @close="picking = null" @assign="fill">
      <div class="board__filters">
        <label for="picker-sort">Sortieren</label>
        <select id="picker-sort" v-model="store.sort" class="board__input">
          <option v-for="option in SORTS" :key="option.value" :value="option.value">{{ option.label }}</option>
        </select>
      </div>
    </PositionPicker>

    <AppDialog v-model:visible="publishOpen" kind="short" header="Zuteilung veröffentlichen?" :style="{ width: '32rem' }">
      <div v-if="board" class="board__confirm">
        <p>{{ assignedCount === 1 ? 'Eine Person ist' : `${assignedCount} Personen sind` }} zugeteilt. Alle Bewerbenden erhalten eine Mitteilung, spätere Änderungen werden einzeln mitgeteilt.</p>
        <p v-if="!staffingMet"><i class="pi pi-exclamation-triangle" aria-hidden="true"></i> {{ staffingText }}</p>
        <label class="board__check"><input v-model="keepOpen" type="checkbox"> <span>Weitere Bewerbungen offen lassen<span v-if="!keepOpen && openCount" class="board__muted"> ({{ openCount === 1 ? 'eine Person erhält' : `${openCount} Personen erhalten` }} sonst „nicht berücksichtigt“)</span></span></label>
      </div>
      <template #footer>
        <Button label="Abbrechen" severity="secondary" outlined @click="publishOpen = false" />
        <Button label="Veröffentlichen" icon="pi pi-send" :loading="publishing" @click="confirmPublish" />
      </template>
    </AppDialog>
  </div>
</template>

<script setup lang="ts">
/** Applications on one side, positions on the other; on a phone one after the other. The draft saves itself. */
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import Button from 'primevue/button'
import AppDialog from '@/components/common/AppDialog.vue'
import SegmentedControl from '@/components/common/SegmentedControl.vue'
import StatusBadge from '@/components/common/StatusBadge.vue'
import { useMobile } from '@/composables/useMobile'
import { ASSIGNMENT_STALE, blockReason, useAssignmentStore, type SortKey } from '@/stores/assignment'
import type { BoardApplicant, DraftTarget } from '@/api/participation'
import { formatDeadline } from '@/utils/portalSessions'
import ApplicantCard, { type TargetOption } from './ApplicantCard.vue'
import PositionPicker from './PositionPicker.vue'

const props = defineProps<{ sessionId: number, canManage?: boolean }>()
const store = useAssignmentStore()
const { isMobile } = useMobile()
const board = computed(() => store.board)

const SORTS: Array<{ value: SortKey, label: string }> = [
  { value: 'applied', label: 'nach Bewerbungszeit' },
  { value: 'fairness', label: 'wer selten dabei war zuerst' },
  { value: 'name', label: 'nach Nachname' },
]

const tab = ref<'slots' | 'people'>('slots')
const selected = ref<number | null>(null)
const dragging = ref<number | null>(null)
const overTarget = ref<DraftTarget | 'pool' | null>(null)
const picking = ref<DraftTarget | null>(null)
const publishOpen = ref(false)
const publishing = ref(false)
const keepOpen = ref(true)

const slotLabel = (id: number) => board.value?.slots.find(s => s.id === id)?.label ?? 'Position'
const fitText = (person: BoardApplicant) => (person.fits.length ? `passt für: ${person.fits.map(slotLabel).join(', ')}` : 'passt für keine Position')

const zones = computed(() => {
  if (!board.value) return []
  const list = board.value.slots.map(slot => {
    const count = Object.values(store.draft).filter(v => v === slot.id).length
    return { target: slot.id as DraftTarget, label: slot.label, max: slot.max, min: slot.min, count, short: count < slot.min }
  })
  if ((board.value.extra_places ?? 0) > 0 || Object.values(store.draft).includes('extra')) {
    const count = Object.values(store.draft).filter(v => v === 'extra').length
    list.push({ target: 'extra', label: board.value.slots.length ? 'Ohne Position' : 'Teilnehmende', max: board.value.extra_places ?? 0, min: 0, count, short: false })
  }
  return list
})
const tabs = computed(() => [
  { value: 'slots' as const, label: 'Positionen', count: assignedCount.value, countLabel: `${assignedCount.value} zugeteilt` },
  { value: 'people' as const, label: 'Bewerbungen', count: openCount.value, countLabel: `${openCount.value} offen` },
])

/** Draft staffing computed locally so the badge follows every move. */
const staffingRows = computed(() => zones.value.filter(z => z.target !== 'extra' && z.min > 0))
const staffingMet = computed(() => staffingRows.value.every(z => !z.short))
const staffingText = computed(() => {
  const missing = staffingRows.value.filter(z => z.short)
  const text = `Mindestbesetzung: ${staffingRows.value.length - missing.length} von ${staffingRows.value.length} erfüllt`
  return missing.length ? `${text}, es fehlt ${missing.map(z => `${z.min - z.count}× ${z.label}`).join(', ')}` : text
})

const assignedCount = computed(() => Object.keys(store.draft).length)
const openCount = computed(() => (board.value?.applicants.length ?? 0) - assignedCount.value)

const stateText = computed(() => {
  if (store.saving) return 'Speichert …'
  if (store.dirty) return store.error ? 'Entwurf nicht gespeichert' : 'Speichert gleich …'
  if (!board.value?.published_at) return 'Entwurf gespeichert, noch nicht veröffentlicht'
  if (store.unpublished) return 'Entwurf gespeichert, weicht von der Veröffentlichung ab'
  return `Veröffentlicht ${formatDeadline(board.value.published_at)} Uhr`
})

function targetOptions(person: BoardApplicant): TargetOption[] {
  if (!board.value) return []
  return zones.value.map(zone => ({
    value: zone.target,
    label: zone.label,
    blocked: blockReason(board.value!, store.draft, person, zone.target),
  }))
}

// ── Choosing: tap a person, then a position; or the other way round ("Platz besetzen") ──
const active = computed(() => {
  const id = dragging.value ?? selected.value
  return board.value?.applicants.find(a => a.member_id === id) ?? null
})
const toggle = (id: number) => { selected.value = selected.value === id ? null : id }

/** Reason shown on a position while a person is chosen or dragged. */
function blockFor(target: DraftTarget): string | null {
  if (!active.value || !board.value || store.draft[active.value.member_id] === target) return null
  return blockReason(board.value, store.draft, active.value, target)
}
function assign(memberId: number, target: DraftTarget | null) {
  const blocked = store.assign(memberId, target)
  if (!blocked) selected.value = null
}

const pickingZone = computed(() => zones.value.find(zone => zone.target === picking.value) ?? null)
const candidates = computed(() => {
  const target = picking.value
  if (target === null || !board.value) return []
  return store.waiting.map(person => ({ person, blocked: blockReason(board.value!, store.draft, person, target) }))
})
function fill(memberId: number) {
  assign(memberId, picking.value)
  const zone = pickingZone.value
  if (!zone || zone.count >= zone.max) picking.value = null
}

// ── Drag and drop with a mouse ──
function onDragStart(person: BoardApplicant, event: DragEvent) {
  if (!props.canManage) return
  dragging.value = person.member_id
  event.dataTransfer?.setData('text/plain', String(person.member_id))
  if (event.dataTransfer) event.dataTransfer.effectAllowed = 'move'
}
function onDragEnd() { dragging.value = null; overTarget.value = null }
function onDrop(target: DraftTarget | null) {
  const id = dragging.value
  onDragEnd()
  if (id !== null) assign(id, target)
}

async function confirmPublish() {
  publishing.value = true
  const ok = await store.publish(keepOpen.value)
  publishing.value = false
  // A refusal is explained on the board, below this window.
  publishOpen.value = false
  if (ok) emit('published')
}
const emit = defineEmits<{ published: [] }>()

onMounted(() => { void store.load(props.sessionId) })
watch(() => props.sessionId, id => { void store.load(id) })
onBeforeUnmount(() => { void store.flush() })
</script>

<style scoped>
.board { display: grid; gap: var(--jf-space-2); min-width: 0; }
.board p { margin: 0; }
.board__row { display: flex; flex-wrap: wrap; gap: var(--jf-space-1); align-items: center; }
.board__conflict { padding: var(--jf-space-1-5) var(--jf-space-2); border: 1px solid var(--jf-color-warning); border-radius: var(--jf-radius-md); background: var(--jf-color-card); display: grid; gap: var(--jf-space-1); }
.board__conflict i { margin-right: var(--jf-space-0-5); }
.board__conflict--error { border-color: var(--jf-color-danger); }
.board__conflict ul { margin: 0; padding-left: var(--jf-space-2); }
.board__columns { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1.6fr); gap: var(--jf-space-2); align-items: start; }
.board__applicants { display: grid; gap: var(--jf-space-1); min-width: 0; border-radius: var(--jf-radius-lg); }
.board__slots { display: grid; grid-template-columns: repeat(auto-fill, minmax(15rem, 1fr)); gap: var(--jf-space-1-5); }
.board__title { margin: 0; font-size: var(--jf-text-md); font-weight: var(--jf-weight-bold); }
.board__filters { display: grid; grid-template-columns: auto minmax(0, 1fr); gap: var(--jf-space-1); align-items: center; color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); }
.board__input { min-height: var(--jf-touch-target); padding: 0 var(--jf-space-1); border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-sm); background: var(--jf-color-card); color: var(--jf-color-text); font: inherit; width: 100%; box-sizing: border-box; min-width: 0; }
.board__list { margin: 0; padding: 0; list-style: none; display: grid; gap: var(--jf-space-1); }
.board__muted { color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); }
.zone { display: grid; align-content: start; gap: var(--jf-space-1); min-width: 0; padding: var(--jf-space-1-5); border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-lg); background: var(--jf-color-card); }
.zone__head { display: flex; justify-content: space-between; gap: var(--jf-space-1); align-items: baseline; }
.zone__count { font-size: var(--jf-text-sm); color: var(--jf-color-text-muted); white-space: nowrap; }
.zone__short { color: var(--jf-color-warning); font-size: var(--jf-text-sm); }
.zone__people { margin: 0; padding: 0; list-style: none; }
.zone__people li { display: flex; align-items: center; min-height: 48px; border-top: 1px solid var(--jf-color-border); }
.zone__people li[draggable='true'] { cursor: grab; }
.zone__person--selected { background: var(--jf-color-selected); }
.zone__name { flex: 1; min-width: 0; min-height: var(--jf-touch-target); display: flex; flex-wrap: wrap; align-items: center; gap: var(--jf-space-0-5); padding: 0; border: 0; background: transparent; color: inherit; font: inherit; font-weight: var(--jf-weight-semibold); text-align: left; }
button.zone__name { cursor: pointer; }
.zone__name i { color: var(--jf-color-warning); }
.zone__people :deep(.p-button) { width: var(--jf-touch-target); height: var(--jf-touch-target); }
.zone__fill { display: flex; align-items: center; gap: var(--jf-space-1); width: 100%; min-height: var(--jf-touch-target); padding: 0 var(--jf-space-1); border: 1px dashed var(--jf-color-border); border-radius: var(--jf-radius-md); background: transparent; color: var(--jf-color-primary); font: inherit; font-weight: var(--jf-weight-semibold); text-align: left; cursor: pointer; }
.zone__fill--target { border: 1px solid var(--jf-color-primary); background: var(--jf-color-selected); color: var(--jf-color-selected-text); }
.zone__fill:focus-visible, .zone__name:focus-visible { outline: var(--jf-focus-ring); outline-offset: -2px; }
.zone--short { border-color: var(--jf-color-warning); }
.zone--over, .board__zone--over { outline: 2px dashed var(--jf-color-primary); outline-offset: 2px; }
.zone--blocked { border-style: dashed; background: var(--jf-color-ground); }
.board__publish { position: sticky; bottom: var(--participation-bottom, 0px); z-index: 4; display: flex; flex-wrap: wrap; align-items: center; justify-content: flex-end; gap: var(--jf-space-1) var(--jf-space-2); padding: var(--jf-space-1-5) var(--jf-space-2); border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-lg); background: var(--jf-color-card); font-size: var(--jf-text-sm); }
.board__publish :deep(.p-button) { min-height: 48px; }
.board__confirm { display: grid; gap: var(--jf-space-1-5); }
.board__check { display: flex; gap: var(--jf-space-1-5); align-items: center; min-height: var(--jf-touch-target); }
.board__check input { flex: none; width: 1.25rem; height: 1.25rem; }
.sr-only { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); white-space: nowrap; }
@media (max-width: 767.98px) {
  .board__columns, .board__slots { grid-template-columns: minmax(0, 1fr); }
  .board__publish { margin: 0 calc(-1 * var(--jf-space-2)); justify-content: center; border-width: 1px 0 0; border-radius: 0; text-align: center; }
  .board__publish :deep(.p-button) { width: 100%; }
}
</style>

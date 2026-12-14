<template>
  <PortalSheet :title="title" :subtitle="subtitle" title-id="entry-form-title" @close="emit('close')">
    <form class="entry-form" novalidate @submit.prevent="save">
      <p v-if="existingCount" class="existing">
        <i class="pi pi-lock" aria-hidden="true"></i>
        <span>{{ existingCount === 1 ? '1 Rückmeldung' : `${existingCount} Rückmeldungen` }} zu diesem Dienst</span>
        <RouterLink v-if="historyTo" :to="historyTo">Im Verlauf ansehen</RouterLink>
      </p>
      <div class="field">
        <label for="entry-type">Eintragstyp</label>
        <select id="entry-type" v-model.number="typeId" class="control" :aria-invalid="!!typeError" aria-describedby="entry-type-error">
          <option :value="0" disabled>Typ auswählen</option>
          <option v-for="type in types" :key="type.id" :value="type.id">
            {{ type.department === null ? `${type.name} (Global)` : type.name }}
          </option>
        </select>
        <small v-if="typeError" id="entry-type-error" class="error">{{ typeError }}</small>
      </div>

      <div v-if="!serviceId" class="field">
        <label for="entry-date">Datum</label>
        <input id="entry-date" v-model="date" type="date" class="control" :max="today" required />
      </div>

      <!-- Werdegang: Zeitraum-Einträge (Dienstgrad, Dienststellung, Funktion) mit Bezeichnung und Ende -->
      <div v-if="!serviceId" class="field">
        <label for="entry-title">Bezeichnung</label>
        <input id="entry-title" v-model="entryTitle" class="control" maxlength="200" placeholder="z. B. Oberfeuerwehrmann, Gerätewart" />
      </div>
      <div v-if="!serviceId" class="field">
        <label for="entry-end">Bis</label>
        <input id="entry-end" v-model="endDate" type="date" class="control" :min="date" />
        <small class="hint">Nur für Zeiträume wie Dienstgrad oder Funktion; leer lassen, wenn es noch gilt.</small>
      </div>

      <div class="field">
        <span id="entry-text-label" class="label">Text</span>
        <TiptapEditor
          v-model="text"
          compact
          label="Text des Eintrags"
          placeholder="Was ist passiert? Was sollen Eltern oder das Team wissen?"
          :show-variables="false"
        />
        <small class="hint">Fett, kursiv, Listen und Links. Bilder sind nicht möglich.</small>
      </div>

      <div v-if="canManageParentNotes" class="visibility" :class="{ 'visibility--on': parentVisible }">
        <div class="visibility__text">
          <label for="entry-parent-visible" class="visibility__label">Für Eltern sichtbar</label>
          <span class="visibility__hint">{{ visibilityHint }}</span>
        </div>
        <ToggleSwitch v-model="parentVisible" input-id="entry-parent-visible" />
      </div>

      <p v-if="error" role="alert" class="error">{{ error }}</p>

      <div class="actions">
        <button type="button" class="btn" @click="emit('close')">Abbrechen</button>
        <button type="submit" class="btn btn--primary" :disabled="saving">{{ saving ? 'Speichert …' : saveLabel }}</button>
      </div>
    </form>
  </PortalSheet>
</template>

<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import type { RouteLocationRaw } from 'vue-router'
import ToggleSwitch from 'primevue/toggleswitch'
import PortalSheet from '@/components/portal/PortalSheet.vue'
import TiptapEditor from '@/components/emails/organisms/TiptapEditor.vue'
import { useEventsStore } from '@/stores/events'
import type { Event } from '@/types/events'
import { getApiErrorMessage } from '@/utils/apiError'
import { toIsoDateLocal } from '@/utils/dateParsing'

interface Props {
  memberId: number
  memberName?: string
  /** Entry to edit; for an entry shown to parents its text must have been revealed first. */
  entry?: Event | null
  /** Creates the entry for this service (attendance view); its date is the service's. */
  serviceId?: number | null
  serviceLabel?: string | null
  serviceDate?: string | null
  canManageParentNotes: boolean
  /** Feedback already written for this person and service (shown without content). */
  existingCount?: number
  historyTo?: RouteLocationRaw | null
}

const props = withDefaults(defineProps<Props>(), {
  memberName: '',
  entry: null,
  serviceId: null,
  serviceLabel: null,
  serviceDate: null,
  existingCount: 0,
  historyTo: null,
})
const emit = defineEmits<{ close: [], saved: [entry: Event] }>()
const eventsStore = useEventsStore()

const today = toIsoDateLocal(new Date()) ?? ''
const typeId = ref<number>(props.entry?.type ?? 0)
const date = ref(props.entry?.datetime ?? props.serviceDate ?? today)
const text = ref(initialText())
const entryTitle = ref(props.entry?.title ?? '')
const endDate = ref(props.entry?.end_date ?? '')
const parentVisible = ref(!!props.entry?.parent_visible)
const saving = ref(false)
const error = ref('')
const typeError = ref('')

function initialText() {
  if (!props.entry) return ''
  if (props.entry.concealed) return eventsStore.revealedTexts[props.entry.id] ?? ''
  return props.entry.notes ?? ''
}

/** Without the right, types shown to parents are not offered (the server would refuse them). */
const types = computed(() => eventsStore.eventTypes.filter(
  type => props.canManageParentNotes || !type.parent_visible || type.id === props.entry?.type,
))
const title = computed(() => {
  if (props.entry) return 'Eintrag bearbeiten'
  return props.memberName ? `Eintrag für ${props.memberName}` : 'Neuer Eintrag'
})
const subtitle = computed(() => props.serviceLabel ? `Dienst ${props.serviceLabel}` : undefined)
const announces = computed(() => parentVisible.value && !props.entry?.published_at)
const saveLabel = computed(() => announces.value ? 'Speichern und Eltern informieren' : 'Speichern')
const visibilityHint = computed(() => {
  if (!parentVisible.value) return 'Nur für Betreuende mit dem Recht für Elternrückmeldungen. Keine Nachricht an Eltern.'
  if (props.entry?.published_at) return 'Eltern sehen die Änderung im Portal; eine neue Nachricht gibt es nicht.'
  return 'Eltern erhalten Push und E-Mail ohne Inhalt und lesen den Text im Elternportal.'
})

// New entries follow the default of their type; an entry being edited keeps its setting.
watch(typeId, id => {
  if (props.entry) return
  const type = eventsStore.eventTypes.find(t => t.id === id)
  parentVisible.value = props.canManageParentNotes && !!type?.parent_visible
})

onMounted(async () => {
  try {
    await eventsStore.fetchEventTypes()
  } catch {
    error.value = 'Eintragstypen konnten nicht geladen werden.'
    return
  }
  if (props.entry || typeId.value) return
  // From the attendance, a type shown to parents is the obvious choice.
  const preferred = props.serviceId && props.canManageParentNotes ? types.value.find(t => t.parent_visible) : undefined
  if (preferred) typeId.value = preferred.id
})

async function save() {
  typeError.value = typeId.value ? '' : 'Bitte einen Eintragstyp wählen.'
  if (typeError.value) return
  saving.value = true
  error.value = ''
  try {
    const data = {
      member: props.memberId,
      type: typeId.value,
      datetime: date.value || today,
      notes: text.value,
      ...(!props.serviceId && { title: entryTitle.value.trim(), end_date: endDate.value || null }),
      ...(props.canManageParentNotes && { parent_visible: parentVisible.value }),
    }
    const saved = props.entry
      ? await eventsStore.updateEvent(props.entry.id, data)
      : await eventsStore.createEvent({ ...data, ...(props.serviceId && { service: props.serviceId }) })
    emit('saved', saved)
  } catch (err) {
    error.value = getApiErrorMessage(err, 'Der Eintrag konnte nicht gespeichert werden.')
  } finally {
    saving.value = false
  }
}
</script>

<style scoped>
.entry-form { display: flex; flex-direction: column; gap: 16px; }
.existing { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; margin: 0; padding: 10px 12px; border-radius: 10px; background: var(--p-content-hover-background); font-size: 14px; }
.existing span { flex: 1; }
.existing a { font-weight: 600; }
.field { display: flex; flex-direction: column; gap: 6px; }
.field > label, .label { font-size: 14px; font-weight: 600; }
.control { min-height: 48px; padding: 0 12px; border: 1px solid var(--p-content-border-color); border-radius: 10px; background: var(--p-content-background); color: var(--p-text-color); font: inherit; }
.hint { font-size: 12px; color: var(--p-text-muted-color); }
.error { margin: 0; color: var(--p-red-700); font-size: 14px; font-weight: 600; }
.app-dark .error { color: var(--p-red-300); }
.visibility { display: flex; align-items: flex-start; gap: 12px; padding: 12px; border: 1px solid var(--p-content-border-color); border-radius: 10px; }
.visibility--on { border-color: var(--p-primary-300, var(--p-primary-color)); background: color-mix(in srgb, var(--p-primary-color), transparent 93%); }
.visibility__text { flex: 1; display: flex; flex-direction: column; gap: 2px; }
.visibility__label { font-weight: 700; }
.visibility__hint { font-size: 13px; color: var(--p-text-muted-color); }
.actions { display: flex; gap: 8px; }
.btn { flex: 1; min-height: 48px; padding: 0 16px; border: 1px solid var(--p-content-border-color); border-radius: 10px; background: transparent; color: var(--p-text-color); font: inherit; font-weight: 600; cursor: pointer; }
.btn--primary { flex: 2; border-color: var(--p-primary-color); background: var(--p-primary-color); color: var(--p-primary-contrast-color); }
.btn:disabled { opacity: 0.6; cursor: not-allowed; }
</style>

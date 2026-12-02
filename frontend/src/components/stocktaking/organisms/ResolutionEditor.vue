<template>
  <div class="resolution">
    <p v-for="hint in position.suggestions" :key="hint.text" class="resolution__hint">
      <i :class="hint.kind === 'move' ? 'pi pi-arrow-right-arrow-left' : 'pi pi-history'" aria-hidden="true"></i>
      <span>{{ hint.text }}</span>
      <button v-if="hint.kind === 'move' && hint.location" type="button" class="link" :disabled="disabled" @click="applyMove(hint.location)">übernehmen</button>
    </p>
    <div class="resolution__row">
      <label class="field">
        <span>Grund</span>
        <select v-model="resolution" :disabled="disabled" @change="saveIfComplete">
          <option value="">Bitte wählen …</option>
          <option value="adjust">Inventurdifferenz (unbekannt / Zählfehler)</option>
          <option v-if="shortage" value="discard">Aussortieren (verloren, beschädigt …)</option>
          <option v-if="shortage && canLoan" value="loan">Ausgabe an Mitglied nachbuchen</option>
          <option value="move">Umlagerung (falsch einsortiert)</option>
        </select>
      </label>
      <label v-if="resolution === 'discard'" class="field">
        <span>Aussortierungsgrund</span>
        <select v-model="discardReason" :disabled="disabled" @change="saveIfComplete">
          <option value="">Bitte wählen …</option>
          <option v-for="(label, code) in DISCARD_REASON_LABELS" :key="code" :value="code">{{ label }}</option>
        </select>
      </label>
      <label v-if="resolution === 'loan'" class="field">
        <span>Mitglied</span>
        <select v-model.number="member" :disabled="disabled" @change="saveIfComplete">
          <option :value="null">Bitte wählen …</option>
          <option v-for="option in memberOptions" :key="option.value" :value="option.value">{{ option.label }}</option>
        </select>
      </label>
      <label v-if="resolution === 'move'" class="field">
        <span>{{ shortage ? 'Liegt tatsächlich in' : 'Fehlt dafür in' }}</span>
        <select v-model.number="location" :disabled="disabled" @change="saveIfComplete">
          <option :value="null">Bitte wählen …</option>
          <option v-for="option in locationOptions" :key="option.id" :value="option.id">{{ option.full_path || option.name }}</option>
        </select>
      </label>
      <label class="field field--note">
        <span>Notiz</span>
        <input v-model="note" type="text" maxlength="500" :disabled="disabled" placeholder="optional" @change="saveIfComplete" />
      </label>
    </div>
    <div class="resolution__actions">
      <span v-if="position.resolution" class="saved"><i class="pi pi-check" aria-hidden="true"></i> geklärt</span>
      <button v-if="position.review_status !== 'recount'" type="button" class="link" :disabled="disabled" @click="emit('recount')">Nachzählen anfordern</button>
      <span v-else class="pending">zum Nachzählen markiert</span>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import type { StorageLocation } from '@/types/inventory'
import { DISCARD_REASON_LABELS, type DiscardReason, type ResolvePayload, type Resolution, type StockCountPosition } from '@/types/stocktaking'

interface Props {
  position: StockCountPosition
  locations: StorageLocation[]
  memberOptions: { value: number; label: string }[]
  canLoan: boolean
  disabled?: boolean
}
const props = withDefaults(defineProps<Props>(), { disabled: false })
const emit = defineEmits<{ save: [payload: ResolvePayload]; recount: [] }>()

const resolution = ref<Resolution>(props.position.resolution)
const discardReason = ref<DiscardReason | ''>(props.position.discard_reason)
const member = ref<number | null>(props.position.resolution_member)
const location = ref<number | null>(props.position.resolution_location)
const note = ref(props.position.resolution_note)

watch(() => props.position, (next) => {
  resolution.value = next.resolution
  discardReason.value = next.discard_reason
  member.value = next.resolution_member
  location.value = next.resolution_location
  note.value = next.resolution_note
})

const shortage = computed(() => (props.position.difference ?? 0) < 0)
const locationOptions = computed(() => props.locations.filter(option => option.id !== props.position.location))

function complete(): boolean {
  if (!resolution.value) return false
  if (resolution.value === 'discard') return Boolean(discardReason.value)
  if (resolution.value === 'loan') return member.value !== null
  if (resolution.value === 'move') return location.value !== null
  return true
}

function saveIfComplete() {
  if (!complete()) return
  emit('save', {
    resolution: resolution.value,
    discard_reason: resolution.value === 'discard' ? discardReason.value : '',
    member: resolution.value === 'loan' ? member.value : null,
    location: resolution.value === 'move' ? location.value : null,
    note: note.value,
  })
}

function applyMove(target: number) {
  resolution.value = 'move'
  location.value = target
  saveIfComplete()
}
</script>

<style scoped>
.resolution { display: flex; flex-direction: column; gap: var(--jf-space-1); }
.resolution__hint {
  margin: 0;
  display: flex;
  align-items: center;
  gap: var(--jf-space-1);
  font-size: var(--jf-text-sm);
  color: var(--jf-color-info);
  background: var(--jf-color-info-surface);
  border-radius: var(--jf-radius-md);
  padding: var(--jf-space-0-5) var(--jf-space-1);
}
.resolution__hint span { flex: 1; }
.resolution__row { display: flex; flex-wrap: wrap; gap: var(--jf-space-1); }
.field { display: flex; flex-direction: column; gap: 2px; font-size: var(--jf-text-xs); color: var(--jf-color-text-muted); flex: 0 1 14rem; }
.field--note { flex: 1 1 10rem; }
.field select, .field input {
  font: inherit;
  font-size: var(--jf-text-sm);
  color: var(--jf-color-text);
  min-height: 2.25rem;
  border: 1px solid var(--p-surface-300);
  border-radius: var(--jf-radius-md);
  padding: 0 var(--jf-space-1);
  background: var(--jf-color-card);
}
.resolution__actions { display: flex; align-items: center; gap: var(--jf-space-2); font-size: var(--jf-text-sm); }
.saved { color: var(--jf-color-success); font-weight: var(--jf-weight-semibold); }
.pending { color: var(--jf-color-warning); font-weight: var(--jf-weight-semibold); }
.link { font: inherit; font-weight: var(--jf-weight-semibold); color: var(--jf-color-primary); background: none; border: 0; padding: 0; cursor: pointer; }
.link:disabled { opacity: 0.5; cursor: default; }
</style>

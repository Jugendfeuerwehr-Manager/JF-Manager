<script setup lang="ts">
import { computed, ref } from 'vue'
import Button from 'primevue/button'
import PortalSheet from '@/components/portal/PortalSheet.vue'
import type { ReasonCategory } from '@/api/participation'
import type { Duty } from '@/types/duties'
import { DUTY_REASONS, dutyWhen } from '@/utils/duties'
import { NOTE_MAX } from '@/utils/portalSessions'

const props = defineProps<{ duty: Duty, busy?: boolean, error?: string | null }>()
const emit = defineEmits<{ close: [], submit: [reason: { category: ReasonCategory, note: string }] }>()

const reason = ref<ReasonCategory>(props.duty.state === 'no' ? props.duty.reason_category : '')
const note = ref(props.duty.state === 'no' ? props.duty.reason_note : '')
const asked = ref(false)
const missing = computed(() => props.duty.reason_required && !reason.value)

function submit() {
  asked.value = true
  if (missing.value) return
  emit('submit', { category: reason.value, note: note.value.trim() })
}
</script>

<template>
  <PortalSheet title="Dienst absagen" :subtitle="`${duty.title} · ${dutyWhen(duty)}`" title-id="decline-sheet-title" @close="emit('close')">
    <fieldset class="reasons" :aria-describedby="asked && missing ? 'decline-reason-error' : undefined">
      <legend>Grund <span v-if="!duty.reason_required" class="optional">(optional)</span></legend>
      <div class="chips">
        <label v-for="option in DUTY_REASONS" :key="option.value" class="chip" :class="{ on: reason === option.value }">
          <input v-model="reason" type="radio" name="decline-reason" :value="option.value">{{ option.label }}
        </label>
      </div>
      <p v-if="asked && missing" id="decline-reason-error" class="error" role="alert">
        <i class="pi pi-exclamation-circle" aria-hidden="true"></i>Bitte wähle einen Grund. Deine Abteilung verlangt ihn bei Absagen.
      </p>
    </fieldset>
    <div class="note">
      <label for="decline-note">Kurzer Hinweis <span class="optional">(optional)</span></label>
      <textarea id="decline-note" v-model="note" rows="2" :maxlength="NOTE_MAX" aria-describedby="decline-note-help"></textarea>
      <span id="decline-note-help" class="help">
        Keine Gesundheitsdetails angeben. Sichtbar für die Dienstverantwortlichen, 90 Tage nach dem Dienst gelöscht. {{ note.length }}/{{ NOTE_MAX }} Zeichen
      </span>
    </div>
    <p v-if="error" class="error" role="alert"><i class="pi pi-exclamation-circle" aria-hidden="true"></i>{{ error }}</p>
    <div class="buttons">
      <Button type="button" label="Abbrechen" severity="secondary" outlined :disabled="busy" @click="emit('close')" />
      <Button type="button" label="Absagen" :loading="busy" :disabled="busy" @click="submit" />
    </div>
  </PortalSheet>
</template>

<style scoped>
.reasons { border: 0; margin: 0; padding: 0; }
legend, .note label { font-size: var(--jf-text-sm); font-weight: var(--jf-weight-semibold); }
legend { margin-bottom: var(--jf-space-1); padding: 0; }
.optional { font-weight: 400; color: var(--jf-color-text-muted); }
.chips { display: flex; flex-wrap: wrap; gap: var(--jf-space-1); }
.chip { display: flex; align-items: center; gap: 6px; box-sizing: border-box; min-height: var(--jf-touch-target); padding: 0 var(--jf-space-1-5); border: 1px solid var(--p-form-field-border-color); border-radius: 999px; font-size: var(--jf-text-sm); cursor: pointer; }
.chip input { margin: 0; accent-color: var(--jf-color-primary); }
.chip.on { border-color: var(--jf-color-primary); box-shadow: inset 0 0 0 1px var(--jf-color-primary); background: var(--jf-color-selected); color: var(--jf-color-selected-text); font-weight: var(--jf-weight-semibold); }
.chip:focus-within { outline: var(--jf-focus-ring); outline-offset: 2px; }
.note { display: flex; flex-direction: column; gap: 6px; }
textarea { padding: 10px 12px; border: 1px solid var(--p-form-field-border-color); border-radius: var(--jf-radius-md); background: var(--p-form-field-background); color: var(--jf-color-text); font: inherit; resize: none; }
.help { font-size: var(--jf-text-xs); color: var(--jf-color-text-muted); }
.error { margin: var(--jf-space-1) 0 0; font-size: var(--jf-text-sm); color: var(--p-red-700); }
.error i { margin-right: var(--jf-space-0-5); }
.app-dark .error { color: var(--p-red-300); }
.buttons { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: var(--jf-space-1); }
.buttons :deep(.p-button) { min-height: 48px; }
</style>

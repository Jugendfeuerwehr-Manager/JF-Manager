<template>
  <div class="block-form-wrap">
  <div class="block-form">
    <section class="block-form__facts" :aria-labelledby="`${idPrefix}-facts`">
      <h3 :id="`${idPrefix}-facts`" class="block-form__heading">Eckdaten</h3>
      <div class="field">
        <label :for="`${idPrefix}-title`">Titel *</label>
        <InputText
          :id="`${idPrefix}-title`"
          :model-value="modelValue.title"
          :invalid="titleMissing"
          class="w-full"
          @update:model-value="set('title', $event ?? '')"
        />
        <small v-if="titleMissing" class="p-error">Bitte Titel eingeben</small>
      </div>

      <!-- Context fields: library (description, category, tags) or plan (kind, place, time, groups). -->
      <slot name="facts" />

      <div class="field-row">
        <div class="field">
          <label :for="`${idPrefix}-duration`">Dauer (Min.)</label>
          <InputNumber
            :input-id="`${idPrefix}-duration`"
            :model-value="modelValue.duration_minutes"
            :min="1"
            :max="480"
            class="w-full"
            @update:model-value="set('duration_minutes', $event ?? 1)"
          />
        </div>
        <div class="field">
          <label :for="`${idPrefix}-color`">Farbe</label>
          <div class="color-row">
            <input
              :id="`${idPrefix}-color`"
              type="color"
              :value="modelValue.color || surface[400]"
              class="color-input"
              @input="set('color', ($event.target as HTMLInputElement).value)"
            />
            <Button
              v-if="modelValue.color"
              label="Keine"
              text
              size="small"
              severity="secondary"
              @click="set('color', '')"
            />
          </div>
        </div>
      </div>

      <div class="field">
        <label :for="`${idPrefix}-folder`">Nextcloud-Ordner-URL</label>
        <InputText
          :id="`${idPrefix}-folder`"
          :model-value="modelValue.nextcloud_folder_url"
          class="w-full"
          placeholder="https://…"
          @update:model-value="set('nextcloud_folder_url', $event ?? '')"
        />
      </div>

      <slot name="settings" />
    </section>

    <div class="block-form__main">
      <div class="field">
        <span :id="`${idPrefix}-content-label`" class="field-label">{{ contentLabel }}</span>
        <BlockEditor
          :model-value="modelValue.content"
          :block-type="blockType"
          :block-id="blockId"
          :aria-labelledby="`${idPrefix}-content-label`"
          placeholder="Ablauf und Inhalt beschreiben …"
          min-height="260px"
          @update:model-value="set('content', $event)"
        />
      </div>

      <div v-if="showPlanningNotes" class="field-row">
        <div class="field">
          <label :for="`${idPrefix}-objective`">Lernziel</label>
          <Textarea
            :id="`${idPrefix}-objective`"
            :model-value="modelValue.learning_objective"
            rows="2"
            auto-resize
            @update:model-value="set('learning_objective', $event ?? '')"
          />
        </div>
        <div class="field">
          <label :for="`${idPrefix}-safety`">Sicherheitshinweise</label>
          <Textarea
            :id="`${idPrefix}-safety`"
            :model-value="modelValue.safety_notes"
            rows="2"
            auto-resize
            @update:model-value="set('safety_notes', $event ?? '')"
          />
        </div>
      </div>

      <BlockResourcesFields
        :session-id="sessionId"
        :instructors="instructors ?? []"
        :show-instructors="instructors !== undefined"
        :materials="modelValue.materials"
        :search-materials="searchMaterials"
        :material-hint="materialHint"
        @update:instructors="emit('update:instructors', $event)"
        @update:materials="set('materials', $event)"
      />

      <section class="block-form__media" :aria-labelledby="`${idPrefix}-media`">
        <h3 :id="`${idPrefix}-media`" class="block-form__heading">Bilder und Anhänge</h3>
        <AssetPanel v-if="blockId" :block-type="blockType" :block-id="blockId" />
        <p v-else class="block-form__hint" role="status">{{ mediaHint }}</p>
      </section>
    </div>
  </div>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import InputText from 'primevue/inputtext'
import InputNumber from 'primevue/inputnumber'
import Textarea from 'primevue/textarea'
import Button from 'primevue/button'
import BlockEditor from '../atoms/BlockEditor.vue'
import AssetPanel from './AssetPanel.vue'
import BlockResourcesFields from './BlockResourcesFields.vue'
import { surface } from '@/theme/palette'
import type { BlockFormValue, InstructorMini, MaterialOption } from '@/types/training'

/**
 * The one form for a block's content, used by the library and the planner, so both
 * edit the same fields the same way. Context fields go into the `facts` and
 * `settings` slots.
 */
interface Props {
  modelValue: BlockFormValue
  blockType: 'library' | 'training'
  /** Saved block; images and attachments need it. */
  blockId: number | null
  idPrefix?: string
  contentLabel?: string
  showPlanningNotes?: boolean
  submitted?: boolean
  /** Planner only: the session's instructors are offered. */
  sessionId?: number | null
  instructors?: InstructorMini[]
  searchMaterials?: (query: string) => Promise<MaterialOption[]>
  materialHint?: string
  mediaHint?: string
}

const props = withDefaults(defineProps<Props>(), {
  idPrefix: 'block',
  contentLabel: 'Inhalt',
  showPlanningNotes: true,
  submitted: false,
  sessionId: null,
  instructors: undefined,
  searchMaterials: undefined,
  materialHint: undefined,
  mediaHint: 'Speichere den Baustein zuerst, um Bilder und Anhänge hinzuzufügen.',
})

const emit = defineEmits<{
  'update:modelValue': [value: BlockFormValue]
  'update:instructors': [value: InstructorMini[]]
}>()

const titleMissing = computed(() => props.submitted && !props.modelValue.title.trim())

function set<K extends keyof BlockFormValue>(key: K, value: BlockFormValue[K]) {
  emit('update:modelValue', { ...props.modelValue, [key]: value })
}
</script>

<style scoped>
/* The form adapts to its own width (dialog or page), not to the viewport. */
.block-form-wrap { container-type: inline-size; }
.block-form {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  gap: var(--jf-space-3);
}
@container (min-width: 760px) {
  .block-form { grid-template-columns: minmax(15rem, 2fr) minmax(0, 3fr); align-items: start; }
}
.block-form__facts,
.block-form__main {
  display: flex;
  flex-direction: column;
  gap: var(--jf-space-2);
  min-width: 0;
}
.block-form__heading {
  margin: 0;
  font-size: var(--jf-text-md);
  font-weight: var(--jf-weight-semibold);
}
.block-form__media { display: grid; gap: var(--jf-space-1); }
.block-form__hint { margin: 0; color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); }
.field { display: flex; flex-direction: column; gap: 0.35rem; min-width: 0; }
.field > label, .field-label { font-size: var(--jf-text-sm); font-weight: var(--jf-weight-medium); color: var(--jf-color-text-muted); }
.field-row { display: grid; grid-template-columns: repeat(auto-fit, minmax(12rem, 1fr)); gap: var(--jf-space-2); }
.color-row { display: flex; align-items: center; gap: var(--jf-space-1); min-height: var(--jf-touch-target); }
.color-input { width: 2.75rem; height: 2.25rem; border: none; background: none; cursor: pointer; }
</style>

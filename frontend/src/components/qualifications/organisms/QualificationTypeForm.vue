<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { useQualificationsStore } from '@/stores/qualifications'
import type { QualificationTypeCreate, QualificationTypeUpdate, QualificationType } from '@/types/qualifications'
import InputText from 'primevue/inputtext'
import InputNumber from 'primevue/inputnumber'
import Textarea from 'primevue/textarea'
import MultiSelect from 'primevue/multiselect'
import InputSwitch from 'primevue/inputswitch'
import Button from 'primevue/button'
import Message from 'primevue/message'
import { moduleEnabled } from '@/composables/useClientConfiguration'
import { getApiErrorMessage } from '@/utils/apiError'

interface Props {
  typeId?: number
  initialData?: QualificationType
}

const props = defineProps<Props>()

const emit = defineEmits<{
  success: [typeId: number]
  cancel: []
}>()

const qualificationsStore = useQualificationsStore()

// Form state
const formData = ref<QualificationTypeCreate>({
  name: '',
  short_name: '',
  expires: false,
  validity_period: null,
  description: '',
  is_medical: false,
  needs_document: true,
  licence_classes: '',
  for_respiratory: false,
  includes: []
})

const loading = ref(false)
const error = ref<string | null>(null)
const isEditMode = computed(() => !!props.typeId || !!props.initialData)

// Load initial data if editing
onMounted(async () => {
  await qualificationsStore.fetchQualificationTypes()
  if (props.initialData) {
    formData.value = {
      name: props.initialData.name,
      short_name: props.initialData.short_name ?? '',
      expires: props.initialData.expires,
      validity_period: props.initialData.validity_period,
      description: props.initialData.description || '',
      is_medical: props.initialData.is_medical ?? false,
      needs_document: props.initialData.needs_document ?? true,
      licence_classes: props.initialData.licence_classes ?? '',
      for_respiratory: props.initialData.for_respiratory ?? false,
      includes: [...(props.initialData.includes ?? [])]
    }
  } else if (props.typeId) {
    // Fetch single type
    const type = qualificationsStore.qualificationTypes.find(t => t.id === props.typeId)
    if (type) {
      formData.value = {
        name: type.name,
        short_name: type.short_name ?? '',
        expires: type.expires,
        validity_period: type.validity_period,
        description: type.description || '',
        is_medical: type.is_medical ?? false,
        needs_document: type.needs_document ?? true,
        licence_classes: type.licence_classes ?? '',
        for_respiratory: type.for_respiratory ?? false,
        includes: [...(type.includes ?? [])]
      }
    }
  }
})

// E18: every other type may be included (a type never includes itself)
const includableTypes = computed(() =>
  qualificationsStore.qualificationTypes
    .filter((t) => t.id !== (props.typeId ?? props.initialData?.id))
    .map((t) => ({ label: t.name, value: t.id }))
)

// Form validation
const isFormValid = computed(() => {
  return formData.value.name.trim().length > 0
})

// Submit handler
const handleSubmit = async () => {
  if (!isFormValid.value) {
    error.value = 'Bitte geben Sie einen Namen ein.'
    return
  }

  loading.value = true
  error.value = null

  try {
    if (isEditMode.value && (props.typeId || props.initialData?.id)) {
      const id = props.typeId || props.initialData!.id
      const updateData: QualificationTypeUpdate = { ...formData.value }
      await qualificationsStore.updateQualificationType(id, updateData)
      emit('success', id)
    } else {
      const newType = await qualificationsStore.createQualificationType(formData.value)
      emit('success', newType.id)
    }
  } catch (err) {
    error.value = getApiErrorMessage(err, 'Fehler beim Speichern des Qualifikationstyps')
  } finally {
    loading.value = false
  }
}

const handleCancel = () => {
  emit('cancel')
}
</script>

<template>
      <Message v-if="error" severity="error" :closable="false">{{ error }}</Message>

      <form @submit.prevent="handleSubmit" class="flex flex-column gap-4">
        <!-- Name -->
        <div class="flex flex-column gap-2">
          <label for="name" class="font-semibold">Name *</label>
          <InputText
            id="name"
            v-model="formData.name"
            placeholder="z.B. Truppmann"
            :disabled="loading"
            class="w-full"
          />
        </div>

        <!-- Kürzel (MPF-Katalog) -->
        <div class="flex flex-column gap-2">
          <label for="short_name" class="font-semibold">Kürzel</label>
          <InputText
            id="short_name"
            v-model="formData.short_name"
            maxlength="10"
            placeholder="leer = wird erzeugt"
            :disabled="loading"
            class="w-full"
            aria-describedby="short_name-help"
          />
          <small id="short_name-help" class="text-color-secondary">
            Kürzel im MPF-Katalog (max. 10 Zeichen). Ändern stellt dort auch die Einträge der Personen um; ein schon vergebenes Kürzel wird nicht übernommen.
          </small>
        </div>

        <!-- Expires -->
        <div class="flex flex-column gap-2">
          <div class="flex items-center gap-3">
            <InputSwitch
              id="expires"
              v-model="formData.expires"
              :disabled="loading"
            />
            <label for="expires" class="font-semibold cursor-pointer">
              Qualifikation läuft ab
            </label>
          </div>
          <small class="text-gray-600">
            Aktivieren, wenn diese Qualifikation nach einer bestimmten Zeit abläuft
          </small>
        </div>

        <!-- Validity Period -->
        <div v-if="formData.expires" class="flex flex-column gap-2">
          <label for="validity_period" class="font-semibold">Gültigkeitsdauer (Monate)</label>
          <InputNumber
            id="validity_period"
            v-model="formData.validity_period"
            placeholder="z.B. 24 für 2 Jahre"
            :disabled="loading"
            :min="1"
            :max="120"
            class="w-full"
            suffix=" Monate"
          />
          <small class="text-gray-600">
            Standardgültigkeitsdauer für diese Qualifikation
          </small>
        </div>

        <!-- Medical (Art. 9 DSGVO) -->
        <div class="flex flex-column gap-2">
          <div class="flex items-center gap-3">
            <InputSwitch
              id="is_medical"
              v-model="formData.is_medical"
              :disabled="loading"
            />
            <label for="is_medical" class="font-semibold cursor-pointer">
              Gesundheitsdaten
            </label>
          </div>
          <small class="text-gray-600">
            Z. B. G26 oder Belastungsübung: Nachweise und Anhänge sieht nur, wer das Gesundheitsrecht hat
          </small>
        </div>

        <!-- Document -->
        <div class="flex flex-column gap-2">
          <div class="flex items-center gap-3">
            <InputSwitch input-id="needs_document" v-model="formData.needs_document" :disabled="loading" />
            <label for="needs_document" class="font-semibold cursor-pointer">Dokument nötig</label>
          </div>
          <small class="text-gray-600">
            Nur dann erscheint ein Nachweis ohne Datei in der Liste „Ohne Nachweis“
          </small>
        </div>

        <!-- Driving licence -->
        <div v-if="moduleEnabled('operations')" class="flex flex-column gap-2">
          <label for="licence_classes" class="font-semibold">Führerscheinklassen</label>
          <InputText id="licence_classes" v-model="formData.licence_classes" maxlength="40" placeholder="z. B. C, C1" :disabled="loading" class="w-full" />
          <small class="text-gray-600">
            Nur bei Führerscheinen: Im Fahrzeugbericht erscheint ein Hinweis, wenn dem Maschinisten die Klasse des Fahrzeugs fehlt
          </small>
        </div>

        <div v-if="moduleEnabled('operations')" class="flex flex-column gap-2">
          <div class="flex items-center gap-3">
            <InputSwitch input-id="for_respiratory" v-model="formData.for_respiratory" :disabled="loading" />
            <label for="for_respiratory" class="font-semibold cursor-pointer">Für Atemschutz nötig</label>
          </div>
          <small class="text-gray-600">
            Fehlt jemandem einer dieser Nachweise, steht im Fahrzeugbericht „Atemschutz prüfen“. Der Grund wird nicht genannt.
          </small>
        </div>

        <!-- Description -->
        <div class="flex flex-column gap-2">
          <label for="description" class="font-semibold">Beschreibung</label>
          <Textarea
            id="description"
            v-model="formData.description"
            rows="3"
            placeholder="Optionale Beschreibung"
            :disabled="loading"
            class="w-full"
          />
        </div>

        <!-- Includes (E18) -->
        <div class="flex flex-column gap-2">
          <label for="includes" class="font-semibold">Schließt ein</label>
          <MultiSelect
            inputId="includes"
            v-model="formData.includes"
            :options="includableTypes"
            optionLabel="label"
            optionValue="value"
            display="chip"
            placeholder="Keine"
            :disabled="loading"
            class="w-full"
          />
          <small class="text-gray-600">
            Wer diese Qualifikation hat, erfüllt auch die hier gewählten (z. B. Truppführer schließt Truppmann ein)
          </small>
        </div>

        <!-- Action Buttons -->
        <div class="flex gap-2 justify-end mt-4">
          <Button
            label="Abbrechen"
            severity="secondary"
            @click="handleCancel"
            :disabled="loading"
          />
          <Button
            type="submit"
            :label="isEditMode ? 'Aktualisieren' : 'Erstellen'"
            :loading="loading"
            :disabled="!isFormValid"
          />
        </div>
      </form>
</template>

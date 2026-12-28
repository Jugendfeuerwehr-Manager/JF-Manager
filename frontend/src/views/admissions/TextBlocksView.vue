<template>
  <AppPage class="adm-page">
    <OverviewHeader title="Textbausteine" subtitle="Wiederkehrende Texte (Hinweise, Erklärungen) für Antragsformulare.">
      <template #actions>
        <AdmButton v-if="canCreate" variant="primary" icon="pi pi-plus" @click="openCreate">Textbaustein anlegen</AdmButton>
      </template>
    </OverviewHeader>
    <AreaTabs />

    <p v-if="store.error" class="adm-page__error" role="alert">{{ store.error }}</p>

    <div class="adm-table-wrap">
      <table class="adm-table">
        <caption class="sr-only">Textbausteine</caption>
        <thead>
          <tr>
            <th scope="col">Titel</th>
            <th scope="col">Gilt für</th>
            <th scope="col">Geändert</th>
            <th scope="col"><span class="sr-only">Aktionen</span></th>
          </tr>
        </thead>
        <tbody>
          <tr v-if="!store.textBlocks.length">
            <td colspan="4" class="adm-table__empty">{{ store.loading ? 'Lade …' : 'Noch kein Textbaustein.' }}</td>
          </tr>
          <tr v-for="block in store.textBlocks" :key="block.id">
            <td>{{ block.title }}</td>
            <td>{{ scopeLabel(block.department) }}</td>
            <td>{{ new Date(block.updated_at).toLocaleDateString('de-DE') }}</td>
            <td class="adm-table__actions">
              <template v-if="block.can_edit">
                <AdmButton variant="ghost" icon="pi pi-pencil" :aria-label="`${block.title} bearbeiten`" @click="openEdit(block)">
                  Bearbeiten
                </AdmButton>
                <AdmButton variant="ghost" icon="pi pi-trash" :aria-label="`${block.title} löschen`" @click="openRemoval(block)">
                  Löschen
                </AdmButton>
              </template>
              <span v-else class="blocks__hint">Nur lesbar</span>
            </td>
          </tr>
        </tbody>
      </table>
    </div>

    <AppDialog v-model:visible="editOpen" :header="editing ? 'Textbaustein bearbeiten' : 'Textbaustein anlegen'" :style="{ width: '34rem' }">
      <form id="text-block-form" class="adm-form" @submit.prevent="save">
        <p v-if="store.error" class="adm-page__error" role="alert">{{ store.error }}</p>
        <AdmField v-if="!editing" input-id="tb-department" label="Gilt für" required>
          <select id="tb-department" v-model="draft.department" class="adm-input">
            <option v-if="auth.isOrgWide" :value="null">Ganze Organisation (alle Abteilungen)</option>
            <option v-for="department in departments.departments" :key="department.id" :value="department.id">
              {{ department.name }}
            </option>
          </select>
        </AdmField>
        <AdmField input-id="tb-title" label="Titel" required>
          <input id="tb-title" v-model="draft.title" class="adm-input" required maxlength="200" />
        </AdmField>
        <AdmField input-id="tb-body" label="Text" required hint="Einfaches HTML ist erlaubt (Absätze, Fettdruck, Listen, Links).">
          <textarea id="tb-body" v-model="draft.body" class="adm-input" rows="8" required></textarea>
        </AdmField>
        <p v-if="editing" class="blocks__hint">
          Veröffentlichte Formularversionen behalten ihren Text; die Änderung gilt ab der nächsten Veröffentlichung.
        </p>
      </form>
      <template #footer>
        <AdmButton variant="ghost" @click="editOpen = false">Abbrechen</AdmButton>
        <AdmButton variant="primary" type="submit" form="text-block-form" icon="pi pi-check" :loading="store.saving">
          {{ editing ? 'Speichern' : 'Anlegen' }}
        </AdmButton>
      </template>
    </AppDialog>

    <AdmConfirmDialog
      :open="removing !== null"
      title="Textbaustein löschen?"
      :busy="store.saving"
      :disabled="!impact"
      :error="removing ? store.error : null"
      @close="closeRemoval"
      @confirm="remove"
    >
      <p>„{{ removing?.title }}“ wird endgültig gelöscht.</p>
      <p v-if="removing?.department === null">Der Baustein steht allen Abteilungen der Organisation zur Verfügung.</p>
      <p v-if="!impact && !store.error">Prüfe Auswirkungen …</p>
      <template v-else-if="impact?.forms.length">
        <p class="blocks__warning" role="note">
          <i class="pi pi-exclamation-triangle" aria-hidden="true"></i>
          <span>
            {{ impact.forms.length === 1 ? 'Ein Formularentwurf verwendet' : `${impact.forms.length} Formularentwürfe verwenden` }}
            den Baustein. Sie behalten den heutigen Text als festen Text; spätere Änderungen am Baustein gibt es dann nicht mehr.
          </span>
        </p>
        <ul class="blocks__forms">
          <li v-for="form in impact.forms" :key="form.id">{{ form.title }}</li>
        </ul>
      </template>
      <p v-if="impact">Bereits veröffentlichte Formularversionen und eingereichte Anträge ändern sich nicht.</p>
    </AdmConfirmDialog>
  </AppPage>
</template>

<script setup lang="ts">
import { onMounted, reactive, ref, computed } from 'vue'
import AppPage from '@/components/layout/AppPage.vue'
import AreaTabs from '@/components/layout/AreaTabs.vue'
import OverviewHeader from '@/components/layout/OverviewHeader.vue'
import AppDialog from '@/components/common/AppDialog.vue'
import AdmButton from '@/components/admissions/atoms/AdmButton.vue'
import AdmField from '@/components/admissions/atoms/AdmField.vue'
import AdmConfirmDialog from '@/components/admissions/molecules/AdmConfirmDialog.vue'
import '@/components/admissions/atoms/admInput.css'
import '@/components/admissions/atoms/admPage.css'
import { useAdmissionFormsStore } from '@/stores/admissionForms'
import { useAuthStore } from '@/stores/auth'
import { useDepartmentsStore } from '@/stores/departments'
import type { AdmissionTextBlock, TextBlockDeletionImpact } from '@/types/admissions'

const store = useAdmissionFormsStore()
const auth = useAuthStore()
const departments = useDepartmentsStore()

const editOpen = ref(false)
const editing = ref<AdmissionTextBlock | null>(null)
const removing = ref<AdmissionTextBlock | null>(null)
const impact = ref<TextBlockDeletionImpact | null>(null)
const draft = reactive<Pick<AdmissionTextBlock, 'title' | 'body' | 'department'>>({ title: '', body: '', department: null })

const canCreate = computed(() => auth.hasPerm('admissions.add_admissiontextblock'))

function scopeLabel(departmentId: number | null): string {
  if (departmentId === null) return 'Ganze Organisation'
  return departments.departments.find((department) => department.id === departmentId)?.name ?? 'Abteilung'
}

function openCreate() {
  editing.value = null
  Object.assign(draft, {
    title: '',
    body: '',
    department: departments.activeDepartmentId ?? departments.departments[0]?.id ?? null
  })
  editOpen.value = true
}

function openEdit(block: AdmissionTextBlock) {
  editing.value = block
  Object.assign(draft, { title: block.title, body: block.body, department: block.department })
  editOpen.value = true
}

async function save() {
  try {
    await store.saveTextBlock({ ...draft }, editing.value?.id)
    editOpen.value = false
  } catch {
    // store.error is shown in the dialog
  }
}

async function openRemoval(block: AdmissionTextBlock) {
  removing.value = block
  impact.value = null
  try {
    impact.value = await store.fetchTextBlockDeletionImpact(block.id)
  } catch {
    // store.error is shown in the dialog
  }
}

function closeRemoval() {
  removing.value = null
  impact.value = null
  store.clearError()
}

async function remove() {
  if (!removing.value) return
  try {
    await store.deleteTextBlock(removing.value.id)
    closeRemoval()
  } catch {
    // store.error is shown in the dialog
  }
}

onMounted(() => store.fetchTextBlocks())
</script>

<style scoped>
.blocks__hint {
  font-size: var(--jf-text-sm);
  color: var(--jf-color-text-muted);
}

.blocks__warning {
  display: flex;
  gap: var(--jf-space-1);
  margin: 0;
  padding: var(--jf-space-1) var(--jf-space-1-5);
  border-radius: var(--jf-radius-md);
  background: var(--jf-color-warning-surface);
  color: var(--jf-color-text);
}

.blocks__forms {
  margin: 0;
  padding-left: var(--jf-space-2);
  color: var(--jf-color-text);
}
</style>

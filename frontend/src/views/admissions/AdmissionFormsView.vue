<template>
  <AppPage class="forms">
    <OverviewHeader
      title="Aufnahmeformulare"
      subtitle="Digitale Aufnahmeanträge gestalten. Antragstellende erreichen ein Formular über einen Voucher-Code oder einen öffentlichen Link."
    >
      <template v-if="canCreate" #actions>
        <AdmButton variant="primary" icon="pi pi-plus" @click="createDialog?.showModal()">Neues Formular</AdmButton>
      </template>
    </OverviewHeader>
    <AreaTabs />

    <p v-if="contextHint" class="forms__context" role="note">{{ contextHint }}</p>
    <p v-if="store.error && !removing" class="forms__error" role="alert">{{ store.error }}</p>
    <p v-if="store.loading" class="forms__state">Lade Formulare …</p>
    <p v-else-if="!store.forms.length" class="forms__state">
      Noch kein Formular. Lege eines an. Die Vorlage „Jugendfeuerwehr“ enthält bereits alle üblichen Abschnitte.
    </p>

    <ul v-else class="forms__list">
      <li v-for="form in store.forms" :key="form.id" class="forms__card">
        <RouterLink :to="{ name: 'admission-form-builder', params: { id: form.id } }" class="forms__link">
          <span class="forms__title">{{ form.title }}</span>
          <span class="forms__meta">
            {{ form.department === null ? 'Ganze Organisation' : departmentName(form.department) }} ·
            {{ form.access === 'public' ? 'öffentlich' : 'nur Voucher' }} ·
            {{ form.current_version ? `Version ${form.current_version.version}` : 'Entwurf' }}
            <!-- Drafts are saved automatically; this only means "not published yet". -->
            <template v-if="form.current_version && form.has_unpublished_changes"> · Entwurf mit unveröffentlichten Änderungen</template>
            <template v-if="!form.is_active"> · inaktiv</template>
            <template v-if="form.application_count"> · {{ form.application_count }} {{ form.application_count === 1 ? 'Antrag' : 'Anträge' }}</template>
          </span>
          <span v-if="!form.can_edit" class="forms__readonly">Nur lesbar</span>
          <span v-else-if="form.draft_issues.length" class="forms__issues">{{ form.draft_issues.length }} Hinweise vor dem Veröffentlichen</span>
        </RouterLink>
        <div v-if="form.can_delete" class="forms__card-actions">
          <AdmButton variant="ghost" icon="pi pi-trash" :aria-label="`${form.title} löschen`" @click="removing = form">Löschen</AdmButton>
        </div>
      </li>
    </ul>

    <dialog ref="createDialog" class="forms__dialog" aria-labelledby="create-title">
      <form class="forms__dialog-body" @submit.prevent="create">
        <h2 id="create-title">Neues Aufnahmeformular</h2>
        <AdmField input-id="new-title" label="Titel" required>
          <input id="new-title" v-model="draft.title" class="adm-input" required maxlength="200" />
        </AdmField>
        <AdmField
          input-id="new-department"
          label="Gilt für"
          hint="Ein Formular der Organisation gilt für alle Abteilungen; wohin ein Antrag geht, entscheidet der Voucher oder die Auswahl im öffentlichen Formular."
        >
          <select id="new-department" v-model="draft.department" class="adm-input">
            <option v-if="auth.isOrgWide" :value="null">Ganze Organisation (alle Abteilungen)</option>
            <option v-for="department in departmentsStore.departments" :key="department.id" :value="department.id">
              {{ department.name }}
            </option>
          </select>
        </AdmField>
        <label class="forms__check">
          <input v-model="draft.from_template" type="checkbox" class="adm-check" />
          Mit Vorlage „Jugendfeuerwehr“ beginnen
        </label>
        <div class="forms__dialog-actions">
          <AdmButton variant="ghost" @click="createDialog?.close()">Abbrechen</AdmButton>
          <AdmButton variant="primary" type="submit" icon="pi pi-check" :loading="creating">Anlegen</AdmButton>
        </div>
      </form>
    </dialog>

    <AdmConfirmDialog
      :open="removing !== null"
      title="Formular löschen?"
      :busy="store.saving"
      :error="removing ? store.error : null"
      @close="closeRemoval"
      @confirm="remove"
    >
      <p>„{{ removing?.title }}“ wird mit allen Versionen endgültig gelöscht.</p>
      <p v-if="removing?.voucher_count">
        {{ removing.voucher_count }} {{ removing.voucher_count === 1 ? 'Voucher wird' : 'Voucher werden' }} damit ungültig.
        Wer einen Code bekommen hat, kann ihn nicht mehr einlösen.
      </p>
      <p v-if="removing?.department === null">Das Formular gilt für alle Abteilungen der Organisation.</p>
    </AdmConfirmDialog>
  </AppPage>
</template>

<script setup lang="ts">
import AppPage from '@/components/layout/AppPage.vue'
import AreaTabs from '@/components/layout/AreaTabs.vue'
import OverviewHeader from '@/components/layout/OverviewHeader.vue'
import { computed, onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { useToast } from 'primevue/usetoast'
import AdmButton from '@/components/admissions/atoms/AdmButton.vue'
import AdmField from '@/components/admissions/atoms/AdmField.vue'
import AdmConfirmDialog from '@/components/admissions/molecules/AdmConfirmDialog.vue'
import '@/components/admissions/atoms/admInput.css'
import { useAdmissionFormsStore } from '@/stores/admissionForms'
import { useAuthStore } from '@/stores/auth'
import { useDepartmentsStore } from '@/stores/departments'
import type { AdmissionForm } from '@/types/admissions'

const store = useAdmissionFormsStore()
const auth = useAuthStore()
const departmentsStore = useDepartmentsStore()
const router = useRouter()
const toast = useToast()
const removing = ref<AdmissionForm | null>(null)

const createDialog = ref<HTMLDialogElement | null>(null)
const creating = ref(false)
const draft = reactive<{ title: string; department: number | null; from_template: boolean }>({
  title: 'Aufnahmeantrag',
  department: null,
  from_template: true
})
const canCreate = computed(() => auth.hasPerm('admissions.add_admissionform'))
// The list follows the department switcher at the top; say which context it shows.
const contextHint = computed(() => {
  const active = departmentsStore.activeDepartment
  if (!active) return ''
  return `Du siehst die Formulare von „${active.name}“ und die der ganzen Organisation. Für eine andere Abteilung wechsle oben im Abteilungs-Switcher.`
})

function closeRemoval() {
  removing.value = null
  store.clearError()
}

async function remove() {
  const form = removing.value
  if (!form) return
  try {
    await store.deleteForm(form.id)
  } catch {
    // store.error is shown in the dialog
    return
  }
  removing.value = null
  toast.add({ severity: 'success', summary: 'Formular gelöscht', detail: form.title, life: 4000 })
}

function departmentName(id: number) {
  return departmentsStore.departments.find((department) => department.id === id)?.name ?? 'Abteilung'
}

async function create() {
  creating.value = true
  try {
    const form = await store.createForm({ ...draft })
    createDialog.value?.close()
    router.push({ name: 'admission-form-builder', params: { id: form.id } })
  } catch {
    // store.error is shown above the list
  } finally {
    creating.value = false
  }
}

onMounted(() => {
  store.fetchForms()
  draft.department = departmentsStore.activeDepartmentId ?? departmentsStore.departments[0]?.id ?? null
})
</script>

<style scoped>
.forms {
  font-family: var(--jf-font-sans);
  color: var(--jf-color-text);
}

.forms__state,
.forms__meta {
  margin: 0;
  color: var(--jf-color-text-muted);
}

.forms__error {
  margin: 0;
  color: var(--jf-color-danger);
}

.forms__list {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(18rem, 1fr));
  gap: var(--jf-space-1-5);
  list-style: none;
  margin: 0;
  padding: 0;
}

.forms__card {
  border: 1px solid var(--jf-color-border);
  border-radius: var(--jf-radius-lg);
  background: var(--jf-color-card);
}

.forms__card:hover {
  border-color: var(--jf-color-primary);
}

.forms__link {
  display: flex;
  flex-direction: column;
  gap: var(--jf-space-0-5);
  padding: var(--jf-space-2);
  color: inherit;
  text-decoration: none;
}

.forms__title {
  font-weight: var(--jf-weight-semibold);
  font-size: var(--jf-text-md);
}

.forms__meta {
  font-size: var(--jf-text-sm);
}

.forms__card {
  display: flex;
  flex-direction: column;
}

.forms__card-actions {
  display: flex;
  justify-content: flex-end;
  padding: 0 var(--jf-space-1) var(--jf-space-1);
}

.forms__context {
  margin: 0;
  font-size: var(--jf-text-sm);
  color: var(--jf-color-text-muted);
}

.forms__readonly {
  align-self: flex-start;
  padding: 0.1rem 0.5rem;
  border-radius: 999px;
  background: var(--jf-color-surface-muted, var(--jf-color-border));
  font-size: var(--jf-text-xs);
  color: var(--jf-color-text-muted);
}

.forms__issues {
  font-size: var(--jf-text-sm);
  color: var(--jf-color-warning);
}

.forms__dialog {
  max-width: 30rem;
  width: calc(100vw - 2rem);
  padding: 0;
  border: 1px solid var(--jf-color-border);
  border-radius: var(--jf-radius-lg);
  background: var(--jf-color-card);
  color: var(--jf-color-text);
}

.forms__dialog::backdrop {
  background: var(--jf-color-backdrop);
}

.forms__dialog-body {
  display: flex;
  flex-direction: column;
  gap: var(--jf-space-1-5);
  padding: var(--jf-space-3);
}

.forms__dialog-body h2 {
  margin: 0;
  font-size: var(--jf-text-lg);
}

.forms__check {
  display: flex;
  align-items: center;
  gap: var(--jf-space-1);
  min-height: var(--jf-touch-target, 44px);
}

.forms__dialog-actions {
  display: flex;
  justify-content: flex-end;
  gap: var(--jf-space-1);
}
</style>

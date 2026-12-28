<template>
  <div class="editor-page">
    <StateView v-if="store.loading" kind="loading" />
    <StateView v-else-if="store.loadError" :kind="stateForError(store.loadError)" @retry="load" />
    <template v-else-if="template">
      <OverviewHeader :title="`${template.name}, ${template.kind === 'total' ? 'Gesamtbericht' : 'Fahrzeugbericht'}`" eyebrow="Berichtsvorlage" :back-to="{ name: 'report-templates' }" back-label="Vorlagen" :subtitle="subtitle">
        <template #actions>
          <Button :label="preview ? 'Bearbeiten' : 'Vorschau'" :icon="preview ? 'pi pi-pencil' : 'pi pi-eye'" severity="secondary" outlined @click="preview = !preview" />
          <Button v-if="editable" :label="`Als Version ${(template.version ?? 0) + 1} veröffentlichen`" icon="pi pi-check" :disabled="!mayPublish" :loading="store.busy" @click="publish" />
        </template>
      </OverviewHeader>
      <Message v-if="store.error" severity="error" :closable="false">{{ store.error }}</Message>
      <Message v-if="!editable" severity="info" :closable="false">Diese Vorlage gehört der Organisation oder einer anderen Abteilung. Du kannst sie ansehen, aber nicht ändern.</Message>

      <section v-if="preview" class="card" aria-label="Vorschau">
        <p class="muted">So sieht der Bericht aus. Antworten in der Vorschau werden nicht gespeichert.</p>
        <ReportQuestions :schema="{ elements }" :answers="answers" :large="template.kind === 'vehicle'" @change="answers = $event" />
      </section>
      <template v-else>
        <section class="card" aria-labelledby="when-title">
          <h2 id="when-title">Wann kommt diese Vorlage?</h2>
          <p v-if="template.is_default" class="muted">Das ist die allgemeine Vorlage. Sie kommt, wenn kein Stichwort passt.</p>
          <label v-else class="field">Stichwörter, durch Komma getrennt
            <InputText v-model="keywords" :disabled="!editable" placeholder="z. B. B 1, B 2, B 3" @change="saveKeywords" />
          </label>
          <label class="field">Name (Einsatzart)<InputText v-model="name" maxlength="30" :disabled="!editable" @change="store.save({ name: name.trim() })" /></label>
          <Button v-if="editable && mayDelete" label="Vorlage entfernen" severity="danger" text class="start" @click="remove" />
        </section>
        <div class="columns">
          <section v-if="editable" class="card" aria-labelledby="add-title">
            <h2 id="add-title">Bausteine</h2>
            <p class="muted">Antippen fügt den Baustein unter dem gewählten ein. Besatzung, Zeiten, Atemschutz und Geräte sind im Fahrzeugbericht immer dabei.</p>
            <Button v-for="type in ELEMENT_TYPES" :key="type.type" :label="type.label" severity="secondary" outlined class="add" @click="add(type.type)" />
          </section>
          <section class="card" aria-labelledby="list-title">
            <h2 id="list-title">Vorlage</h2>
            <p v-if="!elements.length" class="muted">Noch leer. Füge links den ersten Baustein ein.</p>
            <ol class="elements">
              <li v-for="(element, index) in elements" :key="element.id">
                <button type="button" class="element" :class="{ 'is-on': element.id === selectedId }" :aria-pressed="element.id === selectedId" @click="selectedId = element.id">
                  <strong>{{ element.label || 'Ohne Beschriftung' }}{{ element.required ? ' *' : '' }}</strong>
                  <span class="muted">{{ describe(element) }}</span>
                  <span v-if="problems.get(index)" class="problem"><i class="pi pi-exclamation-triangle" aria-hidden="true"></i> {{ problems.get(index) }}</span>
                </button>
              </li>
            </ol>
          </section>
          <ReportElementProperties
            v-if="editable && selected" :key="selected.id" :element="selected" :earlier="elements.slice(0, selectedIndex)" :targets="template.kind === 'total' ? store.options.targets : []"
            :used-targets="usedTargets" :first="selectedIndex === 0" :last="selectedIndex === elements.length - 1" @change="replace" @move="move" @remove="removeElement"
          />
        </div>
      </template>
    </template>
  </div>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import Button from 'primevue/button'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import { useConfirm } from 'primevue/useconfirm'
import { useToast } from 'primevue/usetoast'
import StateView, { stateForError } from '@/components/common/StateView.vue'
import OverviewHeader from '@/components/layout/OverviewHeader.vue'
import ReportQuestions from '@/components/operations/molecules/ReportQuestions.vue'
import ReportElementProperties from '@/components/operations/organisms/ReportElementProperties.vue'
import { useAuthStore } from '@/stores/auth'
import { useReportTemplatesStore } from '@/stores/reportTemplates'
import type { ReportAnswers, ReportElement, ReportElementType } from '@/types/operations'

const ELEMENT_TYPES: { type: ReportElementType; label: string }[] = [
  { type: 'choice', label: 'Auswahl' },
  { type: 'multi', label: 'Mehrfachauswahl' },
  { type: 'yesno', label: 'Ja oder Nein' },
  { type: 'number', label: 'Zahl' },
  { type: 'text', label: 'Freitext' },
  { type: 'heading', label: 'Überschrift' },
  { type: 'hint', label: 'Hinweis' },
]
const route = useRoute()
const router = useRouter()
const toast = useToast()
const confirm = useConfirm()
const store = useReportTemplatesStore()
const template = computed(() => store.current)
const elements = ref<ReportElement[]>([])
const selectedId = ref<string | null>(null)
const preview = ref(false)
const answers = ref<ReportAnswers>({})
const keywords = ref('')
const name = ref('')
const pending = ref(false)
let timer: ReturnType<typeof setTimeout> | null = null

const mayDelete = computed(() => useAuthStore().hasPerm('operations.delete_reporttemplate'))
const editable = computed(() => {
  const department = template.value?.department ?? null
  return department === null ? store.options.organization : store.options.departments.some((entry) => entry.id === department)
})
const selectedIndex = computed(() => elements.value.findIndex((element) => element.id === selectedId.value))
const selected = computed(() => elements.value[selectedIndex.value] ?? null)
const usedTargets = computed(() => elements.value.map((element) => element.target).filter((target): target is string => Boolean(target)))
const problems = computed(() => {
  const rows = pending.value ? [] : (template.value?.problems ?? [])
  return new Map(rows.map((problem) => [Number(problem.path.split('.')[1]), problem.message]))
})
const mayPublish = computed(() => Boolean(template.value?.has_changes && !template.value.problems.length && !pending.value))
const subtitle = computed(() => {
  if (pending.value) return 'Wird gespeichert …'
  if (!template.value?.version) return 'Entwurf. Erst nach dem Veröffentlichen erscheint die Vorlage in Berichten.'
  const changed = template.value.has_changes ? ' Deine Änderungen sind gespeichert, aber noch nicht veröffentlicht.' : ''
  return `Version ${template.value.version} ist aktiv.${changed} Laufende Berichte behalten ihre Version.`
})

function describe(element: ReportElement) {
  const type = ELEMENT_TYPES.find((entry) => entry.type === element.type)?.label ?? ''
  const source = elements.value.find((entry) => entry.key === element.visible_if?.field)
  const target = store.options.targets.find((entry) => entry.key === element.target)
  return [type, source ? `nur bei „${element.visible_if?.equals}“` : '', target ? `MPF-Feld „${target.label}“` : ''].filter(Boolean).join(' · ')
}
function changed() {
  pending.value = true
  if (timer) clearTimeout(timer)
  timer = setTimeout(() => void saveDraft(), 700)
}
async function saveDraft() {
  if (timer) clearTimeout(timer)
  timer = null
  if (!pending.value) return true
  const saved = await store.save({ draft: { elements: elements.value } })
  if (!timer) pending.value = false
  return saved
}
/** Keys stay fixed after creation: answers and placeholders refer to them. */
function newKey(type: ReportElementType) {
  const taken = new Set(elements.value.flatMap((element) => [element.id, element.key]))
  let number = elements.value.length + 1
  while (taken.has(`${type}_${number}`)) number++
  return `${type}_${number}`
}
function add(type: ReportElementType) {
  const id = newKey(type)
  const question = type !== 'heading' && type !== 'hint'
  const element: ReportElement = {
    id, type, label: question ? 'Neue Frage' : type === 'heading' ? 'Überschrift' : 'Hinweis',
    ...(question ? { key: id } : {}),
    ...(type === 'choice' || type === 'multi' ? { options: ['Antwort 1', 'Antwort 2'] } : {}),
  }
  elements.value.splice(selectedIndex.value < 0 ? elements.value.length : selectedIndex.value + 1, 0, element)
  selectedId.value = id
  changed()
}
function replace(element: ReportElement) {
  elements.value.splice(selectedIndex.value, 1, element)
  changed()
}
function move(direction: 1 | -1) {
  const from = selectedIndex.value
  const [element] = elements.value.splice(from, 1)
  if (element) elements.value.splice(from + direction, 0, element)
  changed()
}
function removeElement() {
  const at = selectedIndex.value
  elements.value.splice(at, 1)
  selectedId.value = elements.value[Math.min(at, elements.value.length - 1)]?.id ?? null
  changed()
}
const saveKeywords = () => store.save({ keywords: keywords.value.split(',').map((word) => word.trim()).filter(Boolean) })
async function publish() {
  if (await store.publish()) toast.add({ severity: 'success', summary: `Version ${template.value?.version} ist aktiv`, life: 3000 })
}
function remove() {
  confirm.require({
    header: 'Vorlage entfernen?',
    message: 'Neue Berichte nutzen sie nicht mehr. Vorhandene Berichte behalten ihre Fragen und Antworten.',
    acceptLabel: 'Entfernen',
    rejectLabel: 'Abbrechen',
    accept: async () => {
      if (template.value && (await store.remove(template.value.id))) await router.push({ name: 'report-templates' })
    },
  })
}
async function load() {
  await store.open(Number(route.params.id))
  if (!template.value) return
  elements.value = JSON.parse(JSON.stringify(template.value.draft.elements ?? [])) as ReportElement[]
  selectedId.value = elements.value[0]?.id ?? null
  keywords.value = template.value.keywords.join(', ')
  name.value = template.value.name
}
onMounted(load)
onBeforeUnmount(() => void saveDraft())
</script>

<style scoped src="../../components/operations/organisms/operationCards.css"></style>
<style scoped>
.editor-page { display: grid; grid-template-columns: minmax(0, 1fr); gap: 1.25rem; }
.editor-page :deep(.overview-header) { margin-bottom: 0; }
.columns { display: grid; gap: 1.25rem; align-items: start; }
.add { justify-content: flex-start; }
.start { justify-self: start; }
.elements { list-style: none; margin: 0; padding: 0; display: grid; gap: var(--jf-space-1); }
.element { display: grid; gap: 2px; width: 100%; min-height: 3.5rem; padding: var(--jf-space-1-5); border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-md); background: var(--jf-color-card); color: var(--jf-color-text); font: inherit; font-size: var(--jf-text-sm); text-align: left; cursor: pointer; }
.element.is-on { border-color: var(--jf-color-primary); background: var(--jf-color-selected); }
.element:focus-visible { outline: var(--jf-focus-ring); outline-offset: 2px; }
.problem { color: var(--jf-color-danger); font-weight: var(--jf-weight-semibold); }
@media (min-width: 1100px) { .columns { grid-template-columns: 14rem minmax(0, 1fr) 20rem; } }
</style>

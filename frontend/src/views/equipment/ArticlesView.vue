<template>
  <div class="md">
    <MasterdataNav />

    <section class="card" aria-labelledby="articles-title">
      <div class="head">
        <div>
          <h2 id="articles-title">Artikel</h2>
          <p class="muted">Basisdaten, die viele Stücke teilen. Änderungen am Artikel werden in alle seine Stücke geschrieben – in MPF bleibt jedes Stück vollständig.</p>
        </div>
        <label class="search">
          <i class="pi pi-search" aria-hidden="true"></i>
          <input v-model="filter" type="search" placeholder="Artikel suchen" aria-label="Artikel suchen" />
        </label>
        <Button v-if="mayManage" label="Neuer Artikel" icon="pi pi-plus" size="small" @click="create" />
      </div>

      <StateView v-if="state" :kind="state" @retry="load" />
      <template v-else>
        <details v-if="suggestions.length && mayManage" class="suggest" :open="!articles.length">
          <summary>
            <i class="pi pi-lightbulb" aria-hidden="true"></i>
            {{ suggestions.length }} Vorschläge aus dem Bestand ({{ suggestedPieces.toLocaleString('de-DE') }} Stücke ohne Artikel)
          </summary>
          <p class="muted">Gleiche Gerätegruppe, Bezeichnung, Typ und Hersteller ergeben einen Artikel. Auswahl prüfen und übernehmen – die Stücke ändern sich dabei nicht.</p>
          <div class="suggest__bar">
            <Button :label="picked.length ? `${picked.length} übernehmen` : 'Alle übernehmen'" icon="pi pi-check" size="small" :loading="busy" @click="adopt" />
            <Button v-if="picked.length" label="Auswahl aufheben" text size="small" severity="secondary" @click="picked = []" />
          </div>
          <div v-for="group in suggestionGroups" :key="group.code" class="suggest__group">
            <span class="section__title">{{ group.name }} · {{ group.items.length }}</span>
            <label v-for="item in group.items" :key="item.key" class="suggest__item">
              <Checkbox v-model="picked" :value="item.key" :input-id="`sg-${item.key}`" />
              <span class="suggest__name">{{ [item.name, item.model].filter(Boolean).join(' ') }}<span v-if="item.manufacturer" class="muted"> · {{ item.manufacturer }}</span></span>
              <span class="muted">{{ item.count }} Stück{{ item.count === 1 ? '' : 'e' }}<template v-if="item.sizes.length"> · {{ item.sizes.length }} Größen</template></span>
            </label>
          </div>
        </details>

        <p v-if="!visibleArticles.length" class="muted">{{ articles.length ? 'Kein Artikel passt zur Suche.' : 'Noch keine Artikel angelegt.' }}</p>
        <div v-for="group in articleGroups" :key="group.code" class="list">
          <span class="section__title">{{ group.name }}</span>
          <div v-for="a in group.items" :key="a.id" class="row" :class="{ 'is-open': editing?.id === a.id }">
            <ArticleImage v-if="a.image_id" :article-id="a.id" :image-id="a.image_id" size="sm" class="row__image" />
            <button type="button" class="row__main" @click="edit(a)">
              <span class="row__name">{{ [a.name, a.model].filter(Boolean).join(' ') }}</span>
              <span class="muted">{{ [a.manufacturer, a.category].filter(Boolean).join(' · ') }}</span>
            </button>
            <RouterLink :to="{ name: 'equipment-stock', query: { article: String(a.id) } }" class="row__count">{{ a.count }} Stück{{ a.count === 1 ? '' : 'e' }}</RouterLink>
          </div>
        </div>
      </template>
    </section>

    <AppDialog :visible="Boolean(editing)" :header="editing?.id ? 'Artikel bearbeiten' : 'Neuer Artikel'" :style="{ width: 'min(34rem, 96vw)' }" @update:visible="(v: boolean) => { if (!v) editing = null }">
      <form v-if="editing" class="form" @submit.prevent="save">
        <label v-if="!editing.id" class="field"><span>Gerätegruppe</span>
          <Select v-model="editing.group" :options="groups" option-label="name" option-value="code" placeholder="Gruppe wählen" />
        </label>
        <label class="field"><span>Bezeichnung</span><InputText v-model="editing.name" maxlength="100" required /></label>
        <div class="form__row">
          <label class="field"><span>Typ / Modell</span><InputText v-model="editing.model" maxlength="100" /></label>
          <label class="field"><span>Hersteller</span><InputText v-model="editing.manufacturer" maxlength="100" /></label>
        </div>
        <div class="form__row">
          <label class="field"><span>Kategorie</span><InputText v-model="editing.category" maxlength="100" /></label>
          <label class="field"><span>Aussonderung nach Jahren</span><InputNumber v-model="editing.retire_after_years" :min="1" :max="99" show-buttons /></label>
        </div>
        <label class="field"><span>Beschreibung</span><Textarea v-model="editing.description" rows="3" auto-resize /></label>
        <section v-if="editing.id" class="docs" aria-labelledby="article-docs-title">
          <div class="docs__head">
            <ArticleImage :article-id="editing.id" :image-id="editing.image_id" :alt="`Bild von ${editing.name}`" />
            <div class="docs__text">
              <h3 id="article-docs-title">Bild und Dokumente</h3>
              <p class="muted">Foto, Datenblatt, Konformitätserklärung. Nur im JF Manager – MPF kennt keine Artikel.</p>
              <div v-if="mayManage" class="docs__actions">
                <label class="p-button p-button-sm p-button-outlined p-button-secondary upload-image">
                  <i class="pi pi-camera" aria-hidden="true"></i><span>{{ editing.image_id ? 'Bild ersetzen' : 'Bild hochladen' }}</span>
                  <input type="file" accept="image/*" class="sr-only" @change="uploadImage" />
                </label>
                <Button v-if="editing.image_id" label="Bild entfernen" text size="small" severity="secondary" type="button" @click="setImage(null)" />
              </div>
            </div>
          </div>
          <FileList :files="files" :base-path="`/equipment/articles/${editing.id}/attachments/`" :can-edit="mayManage" :busy="filesBusy" empty-text="Noch keine Dokumente." @upload="uploadFiles" @remove="removeFile" />
          <div v-if="mayManage && otherImages.length" class="docs__pick">
            <span class="muted">Als Artikelbild verwenden:</span>
            <Button v-for="file in otherImages" :key="file.id" :label="file.name" text size="small" type="button" @click="setImage(file.id)" />
          </div>
        </section>
        <p v-if="editing.id && editing.count" class="hint">Speichern schreibt Bezeichnung, Typ, Hersteller und Kategorie in alle {{ editing.count }} Stücke (auch in MPF).</p>
        <div class="form__buttons">
          <Button v-if="editing.id && mayManage" label="Löschen" text severity="danger" type="button" @click="remove" />
          <span class="spacer"></span>
          <Button label="Abbrechen" text severity="secondary" type="button" @click="editing = null" />
          <Button v-if="mayManage" label="Speichern" type="submit" :loading="busy" />
        </div>
      </form>
    </AppDialog>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { RouterLink, useRoute } from 'vue-router'
import Button from 'primevue/button'
import Checkbox from 'primevue/checkbox'
import AppDialog from '@/components/common/AppDialog.vue'
import InputNumber from 'primevue/inputnumber'
import InputText from 'primevue/inputtext'
import Select from 'primevue/select'
import Textarea from 'primevue/textarea'
import { useConfirm } from 'primevue/useconfirm'
import { useToast } from 'primevue/usetoast'
import StateView, { stateForError, type StateKind } from '@/components/common/StateView.vue'
import ArticleImage from '@/components/equipment/ArticleImage.vue'
import FileList from '@/components/equipment/FileList.vue'
import MasterdataNav from '@/components/equipment/MasterdataNav.vue'
import { equipmentApi } from '@/api/equipment'
import type { Article, ArticleSuggestion, FileRow } from '@/types/equipment'
import { classifyApiError, getApiErrorMessage } from '@/utils/apiError'

const route = useRoute()
const toast = useToast()
const confirm = useConfirm()
const articles = ref<Article[]>([])
const suggestions = ref<ArticleSuggestion[]>([])
const mayManage = ref(false)
const state = ref<StateKind | null>('loading')
const busy = ref(false)
const filter = ref('')
const picked = ref<string[]>([])
const editing = ref<Article | null>(null)

const term = computed(() => filter.value.trim().toLocaleLowerCase('de'))
const matches = (text: string) => !term.value || text.toLocaleLowerCase('de').includes(term.value)
const visibleArticles = computed(() => articles.value.filter((a) => matches(`${a.name} ${a.model} ${a.manufacturer} ${a.group_name}`)))
function grouped<T>(items: T[], code: (i: T) => string, name: (i: T) => string) {
  const map = new Map<string, { code: string; name: string; items: T[] }>()
  for (const item of items) {
    const key = code(item)
    if (!map.has(key)) map.set(key, { code: key, name: name(item), items: [] })
    map.get(key)!.items.push(item)
  }
  return [...map.values()]
}
const articleGroups = computed(() => grouped(visibleArticles.value, (a) => a.group, (a) => a.group_name))
const suggestionGroups = computed(() =>
  grouped(suggestions.value.filter((s) => matches(`${s.name} ${s.model} ${s.manufacturer} ${s.group.name}`)), (s) => s.group.code, (s) => s.group.name)
)
const suggestedPieces = computed(() => suggestions.value.reduce((sum, s) => sum + s.count, 0))

async function load() {
  try {
    const [list, sug] = await Promise.all([equipmentApi.articles(), equipmentApi.articleSuggestions()])
    articles.value = list.data
    suggestions.value = sug.data.items
    mayManage.value = sug.data.may_manage
    state.value = null
    const wanted = Number(route.query.id)
    if (wanted && !editing.value) {
      const found = articles.value.find((a) => a.id === wanted)
      if (found) edit(found)
    }
  } catch (error) {
    state.value = stateForError(classifyApiError(error))
  }
}

function edit(article: Article) {
  editing.value = { ...article }
  void loadFiles(article.id)
}

// --- Bild und Dokumente ---------------------------------------------------------------------
const files = ref<FileRow[]>([])
const filesBusy = ref(false)
const otherImages = computed(() => files.value.filter((f) => f.mime.startsWith('image/') && f.id !== editing.value?.image_id))

async function loadFiles(id: number) {
  files.value = []
  try {
    files.value = (await equipmentApi.articleFiles(id)).data
  } catch {
    files.value = []
  }
}
function syncImage(id: number, imageId: number | null) {
  if (editing.value?.id === id) editing.value.image_id = imageId
  const row = articles.value.find((a) => a.id === id)
  if (row) row.image_id = imageId
}
async function uploadFiles(picked: File[], asImage = false) {
  const article = editing.value
  if (!article?.id) return
  filesBusy.value = true
  try {
    const { data } = await equipmentApi.uploadArticleFiles(article.id, picked, asImage)
    files.value = data.attachments
    if (asImage && data.created[0]) syncImage(article.id, data.created[0])
  } catch (error) {
    toast.add({ severity: 'error', summary: 'Nicht hochgeladen', detail: getApiErrorMessage(error, 'Bitte Datei prüfen.'), life: 8000 })
  } finally {
    filesBusy.value = false
  }
}
function uploadImage(event: Event) {
  const input = event.target as HTMLInputElement
  const picked = Array.from(input.files ?? []).slice(0, 1)
  input.value = ''
  if (picked.length) void uploadFiles(picked, true)
}
async function removeFile(file: FileRow) {
  const article = editing.value
  if (!article?.id) return
  try {
    files.value = (await equipmentApi.removeArticleFile(article.id, file.id)).data.attachments
    if (article.image_id === file.id) syncImage(article.id, null)
  } catch (error) {
    toast.add({ severity: 'error', summary: 'Nicht entfernt', detail: getApiErrorMessage(error, 'Bitte erneut versuchen.'), life: 8000 })
  }
}
async function setImage(fileId: number | null) {
  const article = editing.value
  if (!article?.id) return
  try {
    syncImage(article.id, (await equipmentApi.setArticleImage(article.id, fileId)).data.image_id)
  } catch (error) {
    toast.add({ severity: 'error', summary: 'Bild nicht gesetzt', detail: getApiErrorMessage(error, 'Bitte erneut versuchen.'), life: 8000 })
  }
}
const groups = ref<{ code: string; name: string }[]>([])
async function create() {
  if (!groups.value.length) groups.value = (await equipmentApi.groups()).data.filter((g) => g.kind !== 'vehicle')
  editing.value = {
    id: 0, group: groups.value[0]?.code ?? '', group_name: '', name: '', model: '', manufacturer: '', category: '',
    description: '', max_washes: null, retire_after_years: null, count: 0,
  }
}

async function adopt() {
  busy.value = true
  try {
    const { data } = await equipmentApi.adoptArticles(picked.value.length ? picked.value : undefined)
    toast.add({ severity: 'success', summary: `${data.created} Artikel angelegt`, detail: `${data.linked} Stücke zugeordnet`, life: 4000 })
    picked.value = []
    await load()
  } catch (error) {
    toast.add({ severity: 'error', summary: 'Nicht übernommen', detail: getApiErrorMessage(error, 'Bitte erneut versuchen.'), life: 8000 })
  } finally {
    busy.value = false
  }
}

async function save() {
  if (!editing.value) return
  busy.value = true
  try {
    const { group_name: _g, count: _c, id, ...rest } = editing.value
    const { data } = await equipmentApi.saveArticle(id ? { id, ...rest } : rest)
    const updated = 'updated_assets' in data ? (data as { updated_assets: number }).updated_assets : 0
    toast.add({ severity: 'success', summary: 'Artikel gespeichert', detail: updated ? `${updated} Stücke aktualisiert` : undefined, life: 3000 })
    editing.value = null
    await load()
  } catch (error) {
    toast.add({ severity: 'error', summary: 'Nicht gespeichert', detail: getApiErrorMessage(error, 'Bitte erneut versuchen.'), life: 8000 })
  } finally {
    busy.value = false
  }
}

function remove() {
  const article = editing.value
  if (!article) return
  confirm.require({
    header: `„${article.name}“ löschen?`,
    message: article.count ? `Die ${article.count} Stücke bleiben mit ihren Daten erhalten, nur ohne Artikel.` : 'Der Artikel hat keine Stücke.',
    acceptLabel: 'Löschen',
    rejectLabel: 'Abbrechen',
    acceptClass: 'p-button-danger',
    accept: async () => {
      try {
        await equipmentApi.deleteArticle(article.id)
        editing.value = null
        await load()
      } catch (error) {
        toast.add({ severity: 'error', summary: 'Nicht gelöscht', detail: getApiErrorMessage(error, 'Bitte erneut versuchen.'), life: 8000 })
      }
    },
  })
}

onMounted(load)
</script>

<style scoped>
.md { display: grid; grid-template-columns: minmax(0, 1fr); gap: var(--jf-space-2); align-items: start; }
@media (min-width: 1000px) { .md { grid-template-columns: 13rem minmax(0, 56rem); } }
.card { display: grid; gap: var(--jf-space-1-5); padding: var(--jf-space-2); border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-lg); background: var(--jf-color-card); min-width: 0; }
.card h2 { margin: 0; font-size: var(--jf-text-lg); }
.head { display: flex; flex-wrap: wrap; justify-content: space-between; gap: var(--jf-space-1-5); align-items: flex-start; }
.head > div { flex: 1 1 20rem; }
.muted { margin: 0; color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); }
.search { display: flex; align-items: center; gap: var(--jf-space-1); min-height: 2.5rem; padding: 0 var(--jf-space-1); border: 1px solid var(--p-form-field-border-color); border-radius: var(--jf-radius-md); color: var(--jf-color-text-muted); flex: 0 1 16rem; }
.search input { flex: 1; min-width: 0; border: 0; background: transparent; color: var(--jf-color-text); font: inherit; font-size: var(--jf-text-sm); }
.search input:focus { outline: 0; }
.search:focus-within { outline: var(--jf-focus-ring); outline-offset: 2px; }
.suggest { display: grid; gap: var(--jf-space-1); padding: var(--jf-space-1-5); border-radius: var(--jf-radius-md); background: var(--jf-color-ground); }
.suggest summary { cursor: pointer; min-height: 2.5rem; display: flex; align-items: center; gap: var(--jf-space-1); font-weight: var(--jf-weight-semibold); }
.suggest__bar { display: flex; gap: var(--jf-space-1); }
.suggest__group { display: grid; gap: 2px; }
.suggest__item { display: flex; flex-wrap: wrap; align-items: center; gap: var(--jf-space-1); min-height: 2.5rem; font-size: var(--jf-text-sm); cursor: pointer; }
.suggest__name { flex: 1 1 14rem; }
.section__title { padding: var(--jf-space-1) 0 var(--jf-space-0-5); font-size: var(--jf-text-xs); font-weight: var(--jf-weight-bold); letter-spacing: 0.08em; text-transform: uppercase; color: var(--jf-color-text-muted); }
.list { display: grid; }
.row { display: flex; flex-wrap: wrap; align-items: center; gap: var(--jf-space-1); border-top: 1px solid var(--jf-color-border); }
.row.is-open { background: var(--jf-color-selected); }
.row__main { flex: 1 1 16rem; display: grid; gap: 2px; min-height: 3rem; padding: var(--jf-space-0-5) var(--jf-space-1); border: 0; background: none; color: var(--jf-color-text); font: inherit; text-align: left; cursor: pointer; }
.row__main:focus-visible { outline: var(--jf-focus-ring); outline-offset: -2px; }
.row__name { font-size: var(--jf-text-sm); font-weight: var(--jf-weight-semibold); }
.row__image { margin-left: var(--jf-space-1); }
.row__count { padding: 0 var(--jf-space-1); font-size: var(--jf-text-sm); color: var(--jf-color-primary); }
.form { display: grid; gap: var(--jf-space-1-5); }
.form__row { display: grid; grid-template-columns: repeat(auto-fit, minmax(12rem, 1fr)); gap: var(--jf-space-1-5); }
.field { display: grid; gap: 4px; font-size: var(--jf-text-sm); font-weight: var(--jf-weight-semibold); }
.field :deep(input), .field :deep(textarea), .field :deep(.p-inputnumber) { width: 100%; }
.hint { margin: 0; padding: var(--jf-space-1); border-radius: var(--jf-radius-md); background: var(--jf-color-ground); font-size: var(--jf-text-sm); color: var(--jf-color-text-muted); }
.form__buttons { display: flex; flex-wrap: wrap; gap: var(--jf-space-1); align-items: center; }
.docs { display: grid; gap: var(--jf-space-1); padding-top: var(--jf-space-1); border-top: 1px solid var(--jf-color-border); }
.docs h3 { margin: 0; font-size: var(--jf-text-md); }
.docs__head { display: flex; gap: var(--jf-space-1-5); align-items: flex-start; }
.docs__text { display: grid; gap: var(--jf-space-0-5); min-width: 0; }
.docs__actions, .docs__pick { display: flex; flex-wrap: wrap; align-items: center; gap: var(--jf-space-1); }
.upload-image { display: inline-flex; align-items: center; gap: var(--jf-space-1); cursor: pointer; }
.upload-image:focus-within { outline: var(--jf-focus-ring); outline-offset: 2px; }
.sr-only { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); }
.spacer { flex: 1; }
</style>

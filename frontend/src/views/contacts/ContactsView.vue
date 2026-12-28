<template>
  <div class="book-page">
  <OverviewHeader eyebrow="Kommunikation" title="Adressbuch" subtitle="Behörden, Firmen, Hersteller, Prüfstellen und Lieferanten.">
    <template #badge><MpfSyncedBadge /></template>
    <template v-if="mayAdd" #actions><Button label="Neue Adresse" icon="pi pi-plus" @click="openEdit(null)" /></template>
  </OverviewHeader>
  <div class="book" :class="{ 'book--open': Boolean(selected) }">
    <section class="card list-card" aria-label="Adressen">
      <div class="filters">
        <label class="search">
          <i class="pi pi-search" aria-hidden="true"></i>
          <input v-model="query" type="search" placeholder="Name, Ort, PLZ, Ansprechperson" aria-label="Adressbuch durchsuchen" />
        </label>
        <div class="tabs" role="group" aria-label="Auswahl">
          <button v-for="tab in tabs" :key="tab.key" type="button" class="tab" :aria-pressed="kind === tab.key" @click="kind = tab.key">{{ tab.label }}</button>
        </div>
        <Select v-if="categories.length" v-model="category" :options="categoryOptions" option-label="label" option-value="value" placeholder="Alle Adressarten" show-clear class="category" aria-label="Adressart" />
      </div>

      <StateView v-if="state" :kind="state" @retry="load" />
      <template v-else>
        <p v-if="!rows.length" class="muted">{{ query || category ? 'Keine Adresse passt zur Suche.' : kind === 'archived' ? 'Nichts archiviert.' : 'Noch keine Adressen.' }}</p>
        <ul v-else class="rows" aria-label="Adressen">
          <li v-for="row in rows" :key="row.id">
            <button type="button" class="row" :class="{ 'is-open': selected?.id === row.id }" :aria-current="selected?.id === row.id ? 'true' : undefined" @click="select(row.id)">
              <span class="row__icon" aria-hidden="true"><i :class="row.is_supplier ? 'pi pi-truck' : row.person_name && !row.display_name.includes(row.person_name) ? 'pi pi-user' : 'pi pi-building'"></i></span>
              <span class="row__text">
                <span class="row__name">{{ row.display_name }}<span v-if="row.is_supplier" class="badge">Lieferant</span></span>
                <span class="muted">{{ [row.person_name !== row.display_name ? row.person_name : '', [row.postal_code, row.city].filter(Boolean).join(' ')].filter(Boolean).join(' · ') }}</span>
                <span v-if="row.categories.length || row.usage.length" class="row__tags">{{ [...row.categories, ...row.usage].slice(0, 4).join(' · ') }}</span>
              </span>
            </button>
          </li>
        </ul>
      </template>
    </section>

    <section v-if="selected" class="card detail" aria-labelledby="contact-title">
      <div class="detail__head">
        <Button icon="pi pi-arrow-left" text rounded severity="secondary" class="detail__back" aria-label="Zurück zur Liste" @click="selected = null" />
        <div class="detail__title">
          <h2 id="contact-title">{{ selected.display_name }}</h2>
          <p class="muted">{{ [selected.is_supplier ? 'Lieferant' : '', selected.short_name !== selected.display_name ? selected.short_name : '', selected.number && `Nr. ${selected.number}`].filter(Boolean).join(' · ') }}</p>
        </div>
        <Button v-if="mayChange" label="Bearbeiten" icon="pi pi-pencil" size="small" outlined @click="openEdit(selected)" />
      </div>
      <p v-if="selected.archived_at" class="archived"><i class="pi pi-inbox" aria-hidden="true"></i> Archiviert am {{ formatDay(selected.archived_at) }}</p>

      <div class="actions">
        <a v-for="phone in phones" :key="phone.number" :href="telHref(phone.number)" class="action"><i class="pi pi-phone" aria-hidden="true"></i>{{ phone.label }}: {{ phone.number }}</a>
        <a v-if="selected.email_work" :href="`mailto:${selected.email_work}`" class="action"><i class="pi pi-envelope" aria-hidden="true"></i>{{ selected.email_work }}</a>
        <a v-if="selected.website" :href="webHref(selected.website)" target="_blank" rel="noopener" class="action"><i class="pi pi-globe" aria-hidden="true"></i>{{ selected.website }}</a>
        <a v-if="mapQuery" :href="`https://www.openstreetmap.org/search?query=${encodeURIComponent(mapQuery)}`" target="_blank" rel="noopener" class="action"><i class="pi pi-map-marker" aria-hidden="true"></i>Karte</a>
      </div>

      <dl class="facts">
        <template v-if="addressLines.length"><dt>Anschrift</dt><dd><span v-for="line in addressLines" :key="line" class="line">{{ line }}</span></dd></template>
        <template v-if="selected.categories.length"><dt>Adressarten</dt><dd>{{ selected.categories.join(', ') }}</dd></template>
        <template v-if="selected.usage?.length"><dt>Verwendung in MPF</dt><dd>{{ selected.usage.join(', ') }}</dd></template>
        <template v-if="selected.fax_work"><dt>Fax</dt><dd>{{ selected.fax_work }}</dd></template>
        <template v-if="selected.reference"><dt>Unser Zeichen</dt><dd>{{ selected.reference }}</dd></template>
        <template v-if="selected.function"><dt>Funktion</dt><dd>{{ selected.function }}</dd></template>
      </dl>

      <section v-if="selected.people.length" class="sub" aria-labelledby="people-title">
        <h3 id="people-title">Ansprechpersonen</h3>
        <ul class="people">
          <li v-for="person in selected.people" :key="person.id">
            <strong>{{ [person.salutation, person.first_name, person.last_name].filter(Boolean).join(' ') || person.function }}</strong>
            <span v-if="person.function && (person.first_name || person.last_name)" class="muted">{{ person.function }}</span>
            <span class="people__links">
              <a v-if="person.phone" :href="telHref(person.phone)">{{ person.phone }}</a>
              <a v-if="person.mobile" :href="telHref(person.mobile)">{{ person.mobile }}</a>
              <a v-if="person.email" :href="`mailto:${person.email}`">{{ person.email }}</a>
            </span>
          </li>
        </ul>
      </section>

      <section v-if="selected.is_supplier && supplierFacts.length" class="sub" aria-labelledby="supplier-title">
        <h3 id="supplier-title">Konditionen</h3>
        <dl class="facts">
          <template v-for="fact in supplierFacts" :key="fact.label"><dt>{{ fact.label }}</dt><dd>{{ fact.value }}</dd></template>
        </dl>
      </section>

      <section v-if="links && (links.manufactured.length || links.supplied.length || links.inspections.length)" class="sub" aria-labelledby="links-title">
        <h3 id="links-title">Verwendet bei</h3>
        <p v-if="links.manufactured.length" class="muted">Hersteller von {{ links.manufactured.length }}{{ links.manufactured.length === 100 ? '+' : '' }} Stücken:</p>
        <ul v-if="links.manufactured.length" class="link-list">
          <li v-for="asset in links.manufactured.slice(0, linkLimit)" :key="asset.id">
            <RouterLink :to="{ name: 'equipment-stock', query: { asset: String(asset.id) } }">{{ [asset.name, asset.number].filter(Boolean).join(' ') }}</RouterLink>
            <span class="muted"> · {{ asset.group__name }}</span>
          </li>
        </ul>
        <Button v-if="links.manufactured.length > linkLimit" :label="`Alle ${links.manufactured.length} zeigen`" text size="small" @click="linkLimit = 100" />
        <p v-if="links.supplied.length" class="muted">Lieferant von {{ links.supplied.length }} Stücken.</p>
        <p v-if="links.inspections.length" class="muted">Prüfstelle für: {{ links.inspections.map((i) => `${i.name} (${i.count})`).join(', ') }}</p>
      </section>

      <p v-if="selected.notes" class="notes">{{ selected.notes }}</p>

      <div v-if="mayChange || mayDelete" class="detail__foot">
        <Button v-if="mayChange" :label="selected.archived_at ? 'Wiederherstellen' : 'Archivieren'" :icon="selected.archived_at ? 'pi pi-replay' : 'pi pi-inbox'" text size="small" severity="secondary" @click="toggleArchive" />
        <Button v-if="mayDelete && !inUse" label="Löschen" icon="pi pi-trash" text size="small" severity="danger" @click="remove" />
      </div>
    </section>

    <ContactEditDialog v-if="editOpen" v-model:visible="editOpen" :contact="editing" :categories="categories.map((c) => c.name)" @saved="onSaved" />
  </div>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'
import Button from 'primevue/button'
import Select from 'primevue/select'
import { useConfirm } from 'primevue/useconfirm'
import { useToast } from 'primevue/usetoast'
import { useLinkedRecord } from '@/composables/useLinkedRecord'
import StateView, { stateForError, type StateKind } from '@/components/common/StateView.vue'
import OverviewHeader from '@/components/layout/OverviewHeader.vue'
import MpfSyncedBadge from '@/components/layout/MpfSyncedBadge.vue'
import ContactEditDialog from '@/components/contacts/ContactEditDialog.vue'
import { contactsApi, telHref, webHref, type ContactQuery } from '@/api/contacts'
import { useAuthStore } from '@/stores/auth'
import type { Contact, ContactLinks, ContactListRow } from '@/types/contacts'
import { classifyApiError, getApiErrorMessage } from '@/utils/apiError'
import { formatDay } from '@/utils/equipmentDue'

type Tab = 'all' | 'supplier' | 'archived'
const auth = useAuthStore()
const route = useRoute()
const router = useRouter()
const toast = useToast()
const confirm = useConfirm()
const tabs: { key: Tab; label: string }[] = [
  { key: 'all', label: 'Alle' },
  { key: 'supplier', label: 'Lieferanten' },
  { key: 'archived', label: 'Archiv' },
]
const rows = ref<ContactListRow[]>([])
const state = ref<StateKind | null>('loading')
const query = ref('')
const kind = ref<Tab>('all')
const category = ref<string | null>(null)
const categories = ref<{ name: string; count: number }[]>([])
const selected = ref<Contact | null>(null)
const links = ref<ContactLinks | null>(null)
const linkLimit = ref(8)
const editOpen = ref(false)
const editing = ref<Contact | null>(null)

const mayAdd = computed(() => auth.hasPerm('contacts.add_contact'))
const mayChange = computed(() => auth.hasPerm('contacts.change_contact'))
const mayDelete = computed(() => auth.hasPerm('contacts.delete_contact'))
const categoryOptions = computed(() => categories.value.map((c) => ({ label: `${c.name} (${c.count})`, value: c.name })))
const inUse = computed(() => {
  const use = selected.value?.in_use
  return Boolean(use && (use.manufacturer || use.supplier || use.inspections))
})
const phones = computed(() => {
  const c = selected.value
  if (!c) return []
  return [
    { label: 'Telefon', number: c.phone_work },
    { label: 'Mobil', number: c.mobile_work },
    { label: 'Privat', number: c.phone_private },
    { label: 'Mobil privat', number: c.mobile_private },
  ].filter((p) => p.number)
})
const addressLines = computed(() => {
  const c = selected.value
  if (!c) return []
  const person = [c.salutation, c.first_name, c.last_name].filter(Boolean).join(' ')
  return [c.company, c.extra1, c.extra2, person !== c.company ? person : '', c.street, [c.postal_code, c.city].filter(Boolean).join(' '), c.district, c.country].filter(Boolean)
})
const mapQuery = computed(() => {
  const c = selected.value
  return c && (c.street || c.city) ? [c.street, [c.postal_code, c.city].filter(Boolean).join(' ')].filter(Boolean).join(', ') : ''
})
const supplierFacts = computed(() => {
  const c = selected.value
  if (!c) return []
  return [
    { label: 'Unsere Kundennummer', value: c.customer_number },
    { label: 'Kreditorennummer', value: c.creditor_number },
    { label: 'USt-IdNr.', value: c.vat_id },
    { label: 'Rabatt', value: c.discount != null ? `${c.discount} %` : '' },
    { label: 'Zahlungsbedingungen', value: c.payment_terms },
    { label: 'Lieferbedingungen', value: c.delivery_terms },
    { label: 'Onlineshop', value: c.online_shop },
    { label: 'Bank', value: [c.account_holder, c.iban, c.bic, c.bank].filter(Boolean).join(' · ') },
  ].filter((f) => f.value)
})

function params(): ContactQuery {
  return {
    ...(query.value.trim() ? { q: query.value.trim() } : {}),
    ...(kind.value === 'supplier' ? { kind: 'supplier' as const } : {}),
    ...(kind.value === 'archived' ? { archived: '1' as const } : {}),
    ...(category.value ? { category: category.value } : {}),
  }
}

let loadTimer: ReturnType<typeof setTimeout> | undefined
async function load() {
  try {
    rows.value = (await contactsApi.list(params())).data
    state.value = null
  } catch (error) {
    state.value = stateForError(classifyApiError(error))
  }
}
watch([query, kind, category], () => {
  clearTimeout(loadTimer)
  loadTimer = setTimeout(load, 200)
})

async function select(id: number) {
  try {
    selected.value = (await contactsApi.get(id)).data
    linkLimit.value = 8
    links.value = null
    void router.replace({ query: { ...route.query, id: String(id) } })
    const use = selected.value.in_use
    if (use && (use.manufacturer || use.supplier || use.inspections)) links.value = (await contactsApi.links(id)).data
  } catch (error) {
    toast.add({ severity: 'error', summary: 'Adresse nicht geladen', detail: getApiErrorMessage(error, 'Bitte erneut versuchen.'), life: 8000 })
  }
}

async function loadCategories() {
  try {
    categories.value = (await contactsApi.categories()).data
  } catch {
    categories.value = []
  }
}

function openEdit(contact: Contact | null) {
  editing.value = contact
  editOpen.value = true
}

async function onSaved(contact: Contact) {
  await Promise.all([load(), loadCategories()])
  if (contact.id) await select(contact.id)
}

async function toggleArchive() {
  const contact = selected.value
  if (!contact?.id) return
  try {
    selected.value = { ...(await contactsApi.archive(contact.id, Boolean(contact.archived_at))).data }
    await load()
  } catch (error) {
    toast.add({ severity: 'error', summary: 'Nicht geändert', detail: getApiErrorMessage(error, 'Bitte erneut versuchen.'), life: 8000 })
  }
}

function remove() {
  const contact = selected.value
  if (!contact?.id) return
  confirm.require({
    header: `„${contact.display_name}“ löschen?`,
    message: 'Die Adresse wird gelöscht. In MPF wird sie archiviert, weil sie dort noch an Geräten hängen kann.',
    acceptLabel: 'Löschen',
    rejectLabel: 'Abbrechen',
    acceptClass: 'p-button-danger',
    accept: async () => {
      try {
        await contactsApi.remove(contact.id!)
        selected.value = null
        await load()
      } catch (error) {
        toast.add({ severity: 'error', summary: 'Nicht gelöscht', detail: getApiErrorMessage(error, 'Bitte erneut versuchen.'), life: 8000 })
      }
    },
  })
}

onMounted(async () => {
  await Promise.all([load(), loadCategories()])
  const wanted = Number(route.query.id)
  if (wanted) await select(wanted)
})
useLinkedRecord('id', () => selected.value?.id, (id) => void select(id))
</script>

<style scoped>
.book-page { display: grid; grid-template-columns: minmax(0, 1fr); }
.book-page :deep(.overview-header) { margin-bottom: var(--jf-space-2); }
.book { display: grid; grid-template-columns: minmax(0, 1fr); gap: var(--jf-space-2); align-items: start; }
@media (min-width: 1000px) { .book--open { grid-template-columns: minmax(0, 26rem) minmax(0, 1fr); } }
@media (max-width: 999px) { .book--open .list-card { display: none; } }
.card { display: grid; gap: var(--jf-space-1-5); padding: var(--jf-space-2); border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-lg); background: var(--jf-color-card); min-width: 0; }
.muted { margin: 0; color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); }
.filters { display: flex; flex-wrap: wrap; gap: var(--jf-space-1); align-items: center; }
.search { display: flex; align-items: center; gap: var(--jf-space-1); min-height: 2.75rem; padding: 0 var(--jf-space-1); border: 1px solid var(--p-form-field-border-color); border-radius: var(--jf-radius-md); color: var(--jf-color-text-muted); flex: 1 1 14rem; }
.search input { flex: 1; min-width: 0; border: 0; background: transparent; color: var(--jf-color-text); font: inherit; font-size: var(--jf-text-sm); }
.search input:focus { outline: 0; }
.search:focus-within { outline: var(--jf-focus-ring); outline-offset: 2px; }
.tabs { display: inline-flex; border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-md); overflow: hidden; }
.tab { min-height: 2.75rem; padding: 0 var(--jf-space-1-5); border: 0; background: none; color: var(--jf-color-text); font: inherit; font-size: var(--jf-text-sm); cursor: pointer; }
.tab[aria-pressed='true'] { background: var(--jf-color-selected); font-weight: var(--jf-weight-semibold); }
.tab:focus-visible { outline: var(--jf-focus-ring); outline-offset: -2px; }
.category { flex: 1 1 12rem; }
.rows { list-style: none; margin: 0; padding: 0; display: grid; }
.row { display: flex; gap: var(--jf-space-1); align-items: flex-start; width: 100%; min-height: 3.25rem; padding: var(--jf-space-1); border: 0; border-top: 1px solid var(--jf-color-border); background: none; color: var(--jf-color-text); font: inherit; text-align: left; cursor: pointer; }
.row.is-open { background: var(--jf-color-selected); }
.row:focus-visible { outline: var(--jf-focus-ring); outline-offset: -2px; }
.row__icon { flex: none; display: inline-flex; align-items: center; justify-content: center; width: 2rem; height: 2rem; border-radius: 999px; background: var(--jf-color-ground); color: var(--jf-color-text-muted); }
.row__text { display: grid; gap: 2px; min-width: 0; }
.row__name { font-size: var(--jf-text-sm); font-weight: var(--jf-weight-semibold); overflow-wrap: anywhere; }
.row__tags { font-size: var(--jf-text-xs); color: var(--jf-color-text-muted); }
.badge { margin-left: var(--jf-space-1); padding: 0 6px; border-radius: 999px; background: var(--jf-color-ground); font-size: var(--jf-text-xs); font-weight: var(--jf-weight-regular, 400); color: var(--jf-color-text-muted); }
.detail__head { display: flex; gap: var(--jf-space-1); align-items: flex-start; }
.detail__title { flex: 1; min-width: 0; }
.detail__title h2 { margin: 0; font-size: var(--jf-text-xl); overflow-wrap: anywhere; }
@media (min-width: 1000px) { .detail__back { display: none; } }
.archived { margin: 0; display: flex; gap: var(--jf-space-1); align-items: baseline; padding: var(--jf-space-1) var(--jf-space-1-5); border-radius: var(--jf-radius-md); background: var(--jf-color-ground); color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); }
.actions { display: flex; flex-wrap: wrap; gap: var(--jf-space-1); }
.action { display: inline-flex; align-items: center; gap: var(--jf-space-1); min-height: 2.75rem; padding: 0 var(--jf-space-1-5); border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-md); color: var(--jf-color-text); text-decoration: none; font-size: var(--jf-text-sm); overflow-wrap: anywhere; }
.action:hover { background: var(--jf-color-ground); }
.action:focus-visible { outline: var(--jf-focus-ring); outline-offset: 2px; }
.facts { display: grid; grid-template-columns: minmax(7rem, max-content) minmax(0, 1fr); gap: var(--jf-space-0-5) var(--jf-space-2); margin: 0; font-size: var(--jf-text-sm); }
.facts dt { color: var(--jf-color-text-muted); }
.facts dd { margin: 0; overflow-wrap: anywhere; }
.line { display: block; }
.sub { display: grid; gap: var(--jf-space-1); padding-top: var(--jf-space-1); border-top: 1px solid var(--jf-color-border); }
.sub h3 { margin: 0; font-size: var(--jf-text-md); }
.people { list-style: none; margin: 0; padding: 0; display: grid; gap: var(--jf-space-1); }
.people li { display: grid; gap: 2px; font-size: var(--jf-text-sm); }
.people__links { display: flex; flex-wrap: wrap; gap: var(--jf-space-1-5); }
.people__links a, .link-list a { color: var(--jf-color-primary); }
.link-list { margin: 0; padding-left: var(--jf-space-2); display: grid; gap: 2px; font-size: var(--jf-text-sm); }
.notes { margin: 0; white-space: pre-line; font-size: var(--jf-text-sm); }
.detail__foot { display: flex; flex-wrap: wrap; gap: var(--jf-space-1); }
</style>

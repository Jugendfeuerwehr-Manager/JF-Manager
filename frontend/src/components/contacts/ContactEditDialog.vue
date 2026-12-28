<template>
  <AppDialog
    :visible="visible"
    :header="form.id ? `${form.display_name || 'Adresse'} bearbeiten` : 'Neue Adresse'"
    :style="{ width: 'min(48rem, 96vw)' }"
    :breakpoints="{ '640px': '100vw' }"
    @update:visible="emit('update:visible', $event)"
  >
    <form :id="formId" class="edit" novalidate @submit.prevent="save">
      <fieldset class="block">
        <legend>Wer?</legend>
        <div class="kind" role="radiogroup" aria-label="Art der Adresse">
          <label><RadioButton v-model="form.is_supplier" :value="false" input-id="kind-address" /> Adresse</label>
          <label><RadioButton v-model="form.is_supplier" :value="true" input-id="kind-supplier" :disabled="Boolean(form.id)" /> Lieferant</label>
          <small v-if="form.id" class="hint">Die Art lässt sich nach dem Anlegen nicht mehr ändern (in MPF zwei getrennte Listen).</small>
        </div>
        <div class="grid">
          <label class="field field--wide">
            <span>Firma / Behörde</span>
            <InputText v-model="form.company" maxlength="60" :invalid="!!errors.company" autocomplete="organization" />
            <small v-if="errors.company" class="error">{{ errors.company }}</small>
          </label>
          <label class="field"><span>Kurzbezeichnung</span><InputText v-model="form.short_name" maxlength="30" /></label>
          <label class="field"><span>Zusatz</span><InputText v-model="form.extra1" maxlength="60" /></label>
          <label class="field"><span>Anrede</span><InputText v-model="form.salutation" maxlength="15" list="contact-salutations" /></label>
          <label class="field"><span>Vorname</span><InputText v-model="form.first_name" maxlength="60" autocomplete="given-name" /></label>
          <label class="field"><span>Nachname</span><InputText v-model="form.last_name" maxlength="60" autocomplete="family-name" /></label>
          <label v-if="!form.is_supplier" class="field"><span>Funktion</span><InputText v-model="form.function" maxlength="30" /></label>
        </div>
        <div class="field field--wide">
          <span id="cat-label">Adressarten</span>
          <div class="chips" aria-labelledby="cat-label">
            <span v-for="(category, i) in form.categories" :key="category" class="chip">
              {{ category }}
              <button type="button" class="chip__remove" :aria-label="`${category} entfernen`" @click="form.categories.splice(i, 1)"><i class="pi pi-times" aria-hidden="true"></i></button>
            </span>
            <InputText v-model="newCategory" class="chips__input" maxlength="60" list="contact-categories" placeholder="z. B. Hersteller, Prüfstelle" aria-label="Adressart hinzufügen" @keydown.enter.prevent="addCategory" @change="addCategory" />
          </div>
        </div>
      </fieldset>

      <fieldset class="block">
        <legend>Anschrift</legend>
        <div class="grid">
          <label class="field field--wide"><span>Straße</span><InputText v-model="form.street" maxlength="60" autocomplete="street-address" /></label>
          <label class="field">
            <span>PLZ</span>
            <InputText v-model="form.postal_code" maxlength="5" inputmode="numeric" list="contact-places" autocomplete="postal-code" @input="lookupPlace" />
          </label>
          <label class="field"><span>Ort</span><InputText v-model="form.city" maxlength="60" autocomplete="address-level2" /></label>
          <label class="field"><span>Ortsteil</span><InputText v-model="form.district" maxlength="60" /></label>
          <label class="field"><span>Land</span><InputText v-model="form.country" maxlength="60" autocomplete="country-name" /></label>
        </div>
      </fieldset>

      <fieldset class="block">
        <legend>Erreichbarkeit</legend>
        <div class="grid">
          <label class="field"><span>Telefon</span><InputText v-model="form.phone_work" maxlength="20" type="tel" /></label>
          <label class="field"><span>Mobil</span><InputText v-model="form.mobile_work" maxlength="20" type="tel" /></label>
          <label class="field"><span>Fax</span><InputText v-model="form.fax_work" maxlength="20" type="tel" /></label>
          <label class="field">
            <span>E-Mail</span>
            <InputText v-model="form.email_work" maxlength="50" type="email" :invalid="!!errors.email_work" />
            <small v-if="errors.email_work" class="error">{{ errors.email_work }}</small>
          </label>
          <label class="field field--wide"><span>Internet</span><InputText v-model="form.website" maxlength="100" /></label>
        </div>
        <details class="more">
          <summary>Private Nummern</summary>
          <div class="grid">
            <label class="field"><span>Telefon privat</span><InputText v-model="form.phone_private" maxlength="20" type="tel" /></label>
            <label class="field"><span>Mobil privat</span><InputText v-model="form.mobile_private" maxlength="20" type="tel" /></label>
            <label class="field"><span>Fax privat</span><InputText v-model="form.fax_private" maxlength="20" type="tel" /></label>
            <label class="field"><span>E-Mail privat</span><InputText v-model="form.email_private" maxlength="50" type="email" /></label>
          </div>
        </details>
      </fieldset>

      <fieldset class="block">
        <legend>Ansprechpersonen</legend>
        <p v-if="!form.people.length" class="hint">Noch keine. Z. B. Disposition, Kundendienst, Sachbearbeitung.</p>
        <div v-for="(person, i) in form.people" :key="i" class="person">
          <div class="grid">
            <label class="field"><span>Vorname</span><InputText v-model="person.first_name" maxlength="60" /></label>
            <label class="field"><span>Nachname</span><InputText v-model="person.last_name" maxlength="60" /></label>
            <label class="field"><span>Funktion</span><InputText v-model="person.function" maxlength="30" /></label>
            <label class="field"><span>Telefon</span><InputText v-model="person.phone" maxlength="20" type="tel" /></label>
            <label class="field"><span>Mobil</span><InputText v-model="person.mobile" maxlength="20" type="tel" /></label>
            <label class="field"><span>E-Mail</span><InputText v-model="person.email" maxlength="50" type="email" /></label>
          </div>
          <Button icon="pi pi-trash" text rounded severity="secondary" type="button" :aria-label="`Ansprechperson ${i + 1} entfernen`" @click="form.people.splice(i, 1)" />
        </div>
        <Button label="Ansprechperson hinzufügen" icon="pi pi-plus" text size="small" type="button" @click="addPerson" />
      </fieldset>

      <fieldset v-if="form.is_supplier" class="block">
        <legend>Lieferant</legend>
        <div class="grid">
          <label class="field"><span>Unsere Kundennummer</span><InputText v-model="form.customer_number" maxlength="30" /></label>
          <label class="field"><span>Kreditorennummer</span><InputText v-model="form.creditor_number" maxlength="30" /></label>
          <label class="field"><span>USt-IdNr.</span><InputText v-model="form.vat_id" maxlength="20" /></label>
          <label class="field"><span>Rabatt (%)</span><InputNumber v-model="form.discount" :min="0" :max="100" input-id="contact-discount" /></label>
          <label class="field"><span>Zahlungsbedingungen</span><InputText v-model="form.payment_terms" maxlength="30" /></label>
          <label class="field"><span>Lieferbedingungen</span><InputText v-model="form.delivery_terms" maxlength="30" /></label>
          <label class="field field--wide"><span>Onlineshop</span><InputText v-model="form.online_shop" maxlength="100" /></label>
        </div>
        <details class="more" :open="Boolean(form.iban)">
          <summary>Bankverbindung</summary>
          <div class="grid">
            <label class="field"><span>Kontoinhaber</span><InputText v-model="form.account_holder" maxlength="50" /></label>
            <label class="field"><span>IBAN</span><InputText v-model="form.iban" maxlength="30" autocomplete="off" /></label>
            <label class="field"><span>BIC</span><InputText v-model="form.bic" maxlength="11" autocomplete="off" /></label>
            <label class="field"><span>Bank</span><InputText v-model="form.bank" maxlength="27" /></label>
          </div>
        </details>
      </fieldset>

      <label class="field field--wide"><span>Bemerkung</span><Textarea v-model="form.notes" rows="3" auto-resize /></label>

      <datalist id="contact-categories"><option v-for="c in categories" :key="c" :value="c"></option></datalist>
      <datalist id="contact-places"><option v-for="p in places" :key="p.id" :value="p.postal_code">{{ p.city }}{{ p.district ? ` (${p.district})` : '' }}</option></datalist>
      <datalist id="contact-salutations"><option value="Herr"></option><option value="Frau"></option><option value="Firma"></option></datalist>
    </form>
    <template #footer>
      <span v-if="!form.id" class="footer-note">Wird auch in MPF angelegt, sobald der Abgleich läuft.</span>
      <Button label="Abbrechen" text severity="secondary" @click="emit('update:visible', false)" />
      <Button type="submit" :form="formId" :label="form.id ? 'Speichern' : 'Anlegen'" icon="pi pi-check" :loading="busy" />
    </template>
  </AppDialog>
</template>

<script setup lang="ts">
import { reactive, ref } from 'vue'
import Button from 'primevue/button'
import AppDialog from '@/components/common/AppDialog.vue'
import InputNumber from 'primevue/inputnumber'
import InputText from 'primevue/inputtext'
import RadioButton from 'primevue/radiobutton'
import Textarea from 'primevue/textarea'
import { useToast } from 'primevue/usetoast'
import { isAxiosError } from 'axios'
import { contactsApi, emptyContact } from '@/api/contacts'
import type { Contact, Place } from '@/types/contacts'
import { getApiErrorMessage } from '@/utils/apiError'

const props = defineProps<{ visible: boolean; contact?: Contact | null; categories?: string[]; preset?: Partial<Contact> }>()
const emit = defineEmits<{ 'update:visible': [value: boolean]; saved: [contact: Contact] }>()
const toast = useToast()
const formId = `contact-edit-${Math.random().toString(36).slice(2, 8)}`
const form = reactive<Contact>(
  props.contact ? JSON.parse(JSON.stringify(props.contact)) : { ...emptyContact(), ...(props.preset ?? {}) }
)
const errors = reactive<Record<string, string>>({})
const busy = ref(false)
const newCategory = ref('')
const places = ref<Place[]>([])
const categories = props.categories ?? []

function addCategory() {
  const value = newCategory.value.trim()
  if (value && !form.categories.some((c) => c.toLocaleLowerCase('de') === value.toLocaleLowerCase('de'))) form.categories.push(value)
  newCategory.value = ''
}

function addPerson() {
  form.people.push({ salutation: '', first_name: '', last_name: '', function: '', phone: '', mobile: '', email: '', notes: '' })
}

let lookupTimer: ReturnType<typeof setTimeout> | undefined
/** PLZ eingegeben: Orte aus der Ortsliste vorschlagen; bei genau einem Treffer den Ort eintragen. */
function lookupPlace() {
  clearTimeout(lookupTimer)
  const code = form.postal_code.trim()
  if (code.length < 3) return
  lookupTimer = setTimeout(async () => {
    try {
      places.value = (await contactsApi.places(code)).data
      const exact = places.value.filter((p) => p.postal_code === code)
      const only = exact.length === 1 ? exact[0] : undefined
      if (only && !form.city.trim()) {
        form.city = only.city
        if (only.district && !form.district.trim()) form.district = only.district
      }
    } catch {
      places.value = [] // Vorschläge sind eine Hilfe, kein Muss
    }
  }, 250)
}

function validate() {
  for (const key of Object.keys(errors)) delete errors[key]
  if (!form.company.trim() && !form.first_name.trim() && !form.last_name.trim()) errors.company = 'Bitte eine Firma oder einen Namen angeben.'
  if (form.email_work.trim() && !form.email_work.includes('@')) errors.email_work = 'Bitte eine gültige E-Mail-Adresse angeben.'
  return Object.keys(errors).length === 0
}

async function save() {
  addCategory()
  if (!validate()) return
  busy.value = true
  try {
    const people = form.people.filter((p) => p.first_name.trim() || p.last_name.trim() || p.function.trim() || p.phone.trim() || p.email.trim())
    const payload = { ...form, people }
    const { data } = form.id ? await contactsApi.update(form.id, payload) : await contactsApi.create(payload)
    toast.add({ severity: 'success', summary: form.id ? 'Gespeichert' : 'Angelegt', life: 2500 })
    emit('saved', data)
    emit('update:visible', false)
  } catch (error) {
    const data = isAxiosError(error) ? error.response?.data : null
    if (data && typeof data === 'object' && !Array.isArray(data)) {
      for (const [key, value] of Object.entries(data as Record<string, unknown>)) errors[key] = Array.isArray(value) ? String(value[0]) : String(value)
    }
    toast.add({ severity: 'error', summary: 'Nicht gespeichert', detail: getApiErrorMessage(error, 'Bitte Eingaben prüfen.'), life: 8000 })
  } finally {
    busy.value = false
  }
}
</script>

<style scoped>
.edit { display: grid; gap: var(--jf-space-2); }
.block { margin: 0; padding: 0; border: 0; display: grid; gap: var(--jf-space-1); min-width: 0; }
.block legend, .more summary { padding: 0; margin-bottom: var(--jf-space-1); font-size: var(--jf-text-xs); font-weight: var(--jf-weight-bold); letter-spacing: 0.06em; text-transform: uppercase; color: var(--jf-color-text-muted); }
.more summary { cursor: pointer; min-height: 2.5rem; display: flex; align-items: center; }
.grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(min(13rem, 100%), 1fr)); gap: var(--jf-space-1-5); }
.field { display: grid; gap: 4px; align-content: start; font-size: var(--jf-text-sm); font-weight: var(--jf-weight-semibold); min-width: 0; }
.field--wide { grid-column: 1 / -1; }
.field :deep(input), .field :deep(textarea), .field :deep(.p-inputnumber) { width: 100%; }
.kind { display: flex; flex-wrap: wrap; align-items: center; gap: var(--jf-space-2); font-size: var(--jf-text-sm); }
.kind label { display: inline-flex; align-items: center; gap: var(--jf-space-1); min-height: 2.5rem; cursor: pointer; }
.chips { display: flex; flex-wrap: wrap; align-items: center; gap: var(--jf-space-1); }
.chip { display: inline-flex; align-items: center; gap: 4px; padding: 2px 4px 2px var(--jf-space-1); border-radius: 999px; background: var(--jf-color-selected); font-weight: var(--jf-weight-regular, 400); }
.chip__remove { display: inline-flex; align-items: center; justify-content: center; width: 1.75rem; height: 1.75rem; border: 0; border-radius: 999px; background: none; color: inherit; cursor: pointer; }
.chip__remove:focus-visible { outline: var(--jf-focus-ring); }
.chips__input { flex: 1 1 12rem; }
.person { display: flex; gap: var(--jf-space-1); align-items: flex-start; padding: var(--jf-space-1); border-radius: var(--jf-radius-md); background: var(--jf-color-ground); }
.person .grid { flex: 1; }
.hint { margin: 0; font-weight: var(--jf-weight-regular, 400); font-size: var(--jf-text-xs); color: var(--jf-color-text-muted); }
.error { font-weight: var(--jf-weight-regular, 400); font-size: var(--jf-text-xs); color: var(--jf-color-danger); }
.footer-note { margin-right: auto; align-self: center; font-size: var(--jf-text-xs); color: var(--jf-color-text-muted); }
</style>

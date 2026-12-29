<template>
  <PageSection
    title="Platzhalter"
    description="Schreibe sie genau so in deine Word- oder PowerPoint-Datei. Ein Klick kopiert den Platzhalter."
  >
    <StateView v-if="!placeholders" kind="loading" />
    <div v-else class="placeholders">
      <section v-for="group in groups" :key="group.title" class="placeholders__group">
        <h3>{{ group.title }}</h3>
        <ul>
          <li v-for="field in group.fields" :key="field.key">
            <button type="button" :aria-label="`${tag(field.key)} kopieren`" @click="copy(tag(field.key))">
              <code>{{ tag(field.key) }}</code>
            </button>
            <span>{{ field.label }}</span>
          </li>
        </ul>
      </section>

      <section class="placeholders__group">
        <h3>Eigene Felder</h3>
        <p>
          Was sich von Mal zu Mal ändert, etwa das Jahr oder eine Platzierung, schreibst du unter einem selbst gewählten
          Namen in die Vorlage: <code>{{ tag('jahr') }}</code> oder <code>{{ tag('jahr_der_ehrung') }}</code>. Beim Erstellen fragt der
          JF-Manager nach dem Inhalt, gleich für alle oder für jedes Mitglied einzeln. Erlaubt sind Buchstaben, Ziffern
          und <code>_</code>, keine Leerzeichen.
        </p>
      </section>

      <section class="placeholders__group">
        <h3>Foto</h3>
        <p>
          Füge an der gewünschten Stelle irgendein Bild ein und schreibe
          <button type="button" class="placeholders__copy" :aria-label="`${PHOTO} kopieren`" @click="copy(PHOTO)">
            <code>{{ PHOTO }}</code>
          </button>
          in dessen Alternativtext (Rechtsklick auf das Bild). Dort erscheint das Profilbild, passend zugeschnitten.
          Ohne Profilbild bleibt die Stelle leer. Fertige Beispiele: Urkunde (PowerPoint) und Demo.
        </p>
      </section>

      <section class="placeholders__group">
        <h3>Listen und Tabellen</h3>
        <p>
          Eine Tabellenzeile wiederholt sich, wenn darüber und darunter je eine eigene Zeile mit
          <code>{{ '{%tr for … %}' }}</code> und <code>{{ '{%tr endfor %}' }}</code> steht. Diese beiden Zeilen
          verschwinden im fertigen Dokument. Im Fließtext lässt du das <code>tr</code> weg.
        </p>
        <details v-for="list in placeholders.lists" :key="list.key">
          <summary>{{ list.label }}</summary>
          <table>
            <tbody>
              <tr><td :colspan="list.fields.length"><code>{{ loopStart(list) }}</code></td></tr>
              <tr><td v-for="field in list.fields" :key="field.key">
                <code>{{ tag(`${list.item}.${field.key}`) }}</code><small>{{ field.label }}</small>
              </td></tr>
              <tr><td :colspan="list.fields.length"><code>{{ LOOP_END }}</code></td></tr>
            </tbody>
          </table>
          <Button label="Tabelle kopieren" icon="pi pi-copy" size="small" text @click="copy(tableText(list))" />
        </details>
      </section>

      <section class="placeholders__group">
        <h3>Bedingungen</h3>
        <p>
          Text nur in bestimmten Fällen: <code>{{ CONDITION }}</code>. Auch eine Angabe oder Liste allein geht:
          <code>{{ '{% if gruppen %} … {% endif %}' }}</code> erscheint nur, wenn etwas eingetragen ist.
        </p>
      </section>
    </div>
  </PageSection>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { useToast } from 'primevue/usetoast'
import Button from 'primevue/button'
import StateView from '@/components/common/StateView.vue'
import PageSection from '@/components/layout/PageSection.vue'
import type { DocumentPlaceholderList, DocumentPlaceholders } from '@/types/documents'

const props = defineProps<{ placeholders: DocumentPlaceholders | null }>()
const toast = useToast()

const PHOTO = '{{ foto }}'
const LOOP_END = '{%tr endfor %}'
const CONDITION = '{% if geschlecht == "Weiblich" %}Liebe{% else %}Lieber{% endif %}'

const groups = computed(() => {
  if (!props.placeholders) return []
  return [
    { title: 'Mitglied', fields: props.placeholders.fields },
    { title: 'Zusatzfelder', fields: props.placeholders.extra_fields },
  ].filter((group) => group.fields.length)
})

function tag(key: string) {
  return `{{ ${key} }}`
}

function loopStart(list: DocumentPlaceholderList) {
  return `{%tr for ${list.item} in ${list.key} %}`
}

/** Tab-separated rows: Word turns them into a table ("Text in Tabelle umwandeln"). */
function tableText(list: DocumentPlaceholderList) {
  return [loopStart(list), list.fields.map((field) => tag(`${list.item}.${field.key}`)).join('\t'), LOOP_END].join('\n')
}

async function copy(text: string) {
  try {
    await navigator.clipboard.writeText(text)
    toast.add({ severity: 'success', summary: 'Kopiert', detail: text.split('\n')[0], life: 2000 })
  } catch {
    toast.add({ severity: 'warn', summary: 'Kopieren nicht möglich', detail: 'Bitte von Hand abschreiben.', life: 4000 })
  }
}
</script>

<style scoped>
.placeholders {
  display: flex;
  flex-direction: column;
  gap: var(--jf-space-3);
}

.placeholders__group h3 {
  margin: 0 0 var(--jf-space-1);
  font-size: var(--jf-text-md);
}

.placeholders__group p {
  max-width: 75ch;
  margin: 0 0 var(--jf-space-1);
}

.placeholders__group ul {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(min(100%, 20rem), 1fr));
  gap: var(--jf-space-0-5) var(--jf-space-2);
  margin: 0;
  padding: 0;
  list-style: none;
}

.placeholders__group li {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--jf-space-1);
  font-size: var(--jf-text-sm);
}

.placeholders__group li button,
.placeholders__copy {
  padding: var(--jf-space-0-5) 0;
  border: 0;
  background: none;
  cursor: pointer;
}

.placeholders__group li button:focus-visible,
.placeholders__copy:focus-visible {
  outline: var(--jf-focus-ring);
}

@media (pointer: coarse) {
  .placeholders__group li button,
  .placeholders summary {
    min-height: 44px;
  }

  .placeholders summary {
    padding: 10px 0;
  }
}

.placeholders code {
  padding: 2px 6px;
  border-radius: var(--jf-radius-md);
  background: var(--surface-hover);
  color: var(--jf-color-text);
  font-size: var(--jf-text-sm);
  overflow-wrap: anywhere;
}

.placeholders details {
  padding: var(--jf-space-1) 0;
  border-top: 1px solid var(--jf-color-border);
  overflow-x: auto;
}

.placeholders summary {
  cursor: pointer;
  font-weight: var(--jf-weight-medium);
}

.placeholders table {
  margin-top: var(--jf-space-1);
  border-collapse: collapse;
}

.placeholders td {
  padding: var(--jf-space-1);
  border: 1px solid var(--jf-color-border);
  vertical-align: top;
}

.placeholders td code {
  white-space: nowrap;
}

.placeholders td small {
  display: block;
  margin-top: 4px;
  color: var(--jf-color-text-muted);
}
</style>

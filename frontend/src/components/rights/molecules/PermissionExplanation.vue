<template>
  <aside class="explanation" :aria-label="entry ? `Erklärung: ${title}` : 'Erklärung'">
    <template v-if="entry">
      <p class="kicker">{{ kicker }}</p>
      <h4>{{ title }}</h4>
      <span v-if="granted !== null" class="state" :class="{ on: granted }">{{ granted ? grantedText : notGrantedText }}</span>
      <dl>
        <dt>Erlaubt</dt>
        <dd>{{ entry.right.allows }}</dd>
        <template v-if="entry.right.not_allows">
          <dt>Erlaubt nicht</dt>
          <dd>{{ entry.right.not_allows }}</dd>
        </template>
        <template v-if="scope">
          <dt>Wirkt</dt>
          <dd>{{ scope }}</dd>
        </template>
        <template v-if="needs.length">
          <dt>Setzt voraus</dt>
          <dd>{{ needs.join(', ') }}</dd>
        </template>
      </dl>
      <p v-if="entry.right.sensitive" class="sensitive">
        Sensibel: betrifft besonders geschützte Daten von Kindern und Jugendlichen oder die Verwaltung. Nur vergeben, wenn die Aufgabe es braucht.
      </p>
      <p class="technical">Technischer Name: <code>{{ entry.right.name }}</code></p>
    </template>
    <p v-else class="empty">Ein Recht anklicken, um zu sehen, was es genau erlaubt.</p>
  </aside>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { rightTitle, type IndexedRight } from '@/utils/permissionMatrix'

interface Props {
  entry: IndexedRight | null
  index: Map<string, IndexedRight>
  granted?: boolean | null
  scope?: string
  kicker?: string
  grantedText?: string
  notGrantedText?: string
}

const props = withDefaults(defineProps<Props>(), {
  granted: null,
  scope: '',
  kicker: 'Einzelnes Recht',
  grantedText: 'Erlaubt',
  notGrantedText: 'Nicht erlaubt',
})

const title = computed(() => (props.entry ? rightTitle(props.entry.right.name, props.index) : ''))
const needs = computed(() => (props.entry?.right.needs ?? []).map(name => rightTitle(name, props.index)))
</script>

<style scoped>
.explanation {
  display: flex;
  flex-direction: column;
  gap: var(--jf-space-1);
  padding: var(--jf-space-2) var(--jf-space-3);
  border: 1px solid var(--jf-color-border);
  border-radius: var(--jf-radius-lg);
  background: var(--jf-color-ground);
}
.kicker { margin: 0; font-size: var(--jf-text-xs); font-weight: var(--jf-weight-bold); letter-spacing: 0.06em; text-transform: uppercase; color: var(--jf-color-text-muted); }
h4 { margin: 0; font-size: var(--jf-text-lg); }
.state { align-self: flex-start; padding: 0 var(--jf-space-1); border-radius: 999px; font-size: var(--jf-text-xs); font-weight: var(--jf-weight-semibold); background: var(--jf-color-border); color: var(--jf-color-text-muted); }
.state.on { background: var(--jf-color-success-surface); color: var(--jf-color-success); }
dl { margin: 0; display: grid; gap: var(--jf-space-0-5); }
dt { margin-top: var(--jf-space-1); font-size: var(--jf-text-xs); font-weight: var(--jf-weight-bold); text-transform: uppercase; color: var(--jf-color-text-muted); }
dd { margin: 0; }
.sensitive { margin: 0; padding: var(--jf-space-1) var(--jf-space-1-5); border-radius: var(--jf-radius-md); background: var(--jf-color-danger-surface); color: var(--jf-color-danger); font-size: var(--jf-text-sm); }
.technical { margin: 0; padding-top: var(--jf-space-1); border-top: 1px solid var(--jf-color-border); font-size: var(--jf-text-xs); color: var(--jf-color-text-muted); }
code { font-family: var(--jf-font-mono); overflow-wrap: anywhere; }
.empty { margin: 0; color: var(--jf-color-text-muted); }
</style>

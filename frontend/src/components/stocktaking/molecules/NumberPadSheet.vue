<template>
  <div v-if="open" class="pad-backdrop" @click.self="close">
    <section class="pad" role="dialog" aria-modal="true" :aria-label="`Menge für ${title} eingeben`">
      <header class="pad__head">
        <div class="pad__title">
          <span class="pad__sub">{{ subtitle }}</span>
          <strong>{{ title }}</strong>
        </div>
        <output class="pad__display" :class="{ 'pad__display--empty': !buffer }" aria-live="polite">{{ buffer || '0' }}</output>
      </header>
      <div class="pad__keys">
        <button v-for="digit in ['1', '2', '3']" :key="digit" type="button" class="pad__key" @click="press(digit)">{{ digit }}</button>
        <button type="button" class="pad__key pad__key--light" @click="close">Abbruch</button>
        <button v-for="digit in ['4', '5', '6']" :key="digit" type="button" class="pad__key" @click="press(digit)">{{ digit }}</button>
        <button type="button" class="pad__key pad__key--light" aria-label="Löschen" @click="buffer = buffer.slice(0, -1)">
          <i class="pi pi-delete-left" aria-hidden="true"></i>
        </button>
        <button v-for="digit in ['7', '8', '9']" :key="digit" type="button" class="pad__key" @click="press(digit)">{{ digit }}</button>
        <button type="button" class="pad__key pad__key--primary" :disabled="!buffer" @click="submit('set')">Setzen</button>
        <button type="button" class="pad__key pad__key--light" :disabled="!buffer" @click="submit('add')">dazu +</button>
        <button type="button" class="pad__key" @click="press('0')">0</button>
        <span class="pad__note">„dazu +“ für einen weiteren Stapel</span>
      </div>
    </section>
  </div>
</template>

<script setup lang="ts">
import { ref, watch } from 'vue'

interface Props {
  open: boolean
  title: string
  subtitle?: string
}
const props = withDefaults(defineProps<Props>(), { subtitle: 'Menge setzen' })
const emit = defineEmits<{ set: [quantity: number]; add: [quantity: number]; close: [] }>()

const buffer = ref('')
watch(() => props.open, () => { buffer.value = '' })

function press(digit: string) {
  if (buffer.value.length >= 4) return
  buffer.value = buffer.value === '0' ? digit : buffer.value + digit
}

function submit(kind: 'set' | 'add') {
  if (!buffer.value) return
  const quantity = Number.parseInt(buffer.value, 10)
  if (kind === 'set') emit('set', quantity)
  else emit('add', quantity)
}

function close() {
  emit('close')
}
</script>

<style scoped>
.pad-backdrop {
  position: fixed;
  inset: 0;
  z-index: 1100;
  background: var(--jf-color-backdrop);
  display: flex;
  align-items: flex-end;
  justify-content: center;
}
.pad {
  width: 100%;
  max-width: 30rem;
  background: var(--jf-color-card);
  border-radius: 1.1rem 1.1rem 0 0;
  padding: var(--jf-space-1-5) var(--jf-space-1-5) calc(var(--jf-space-2) + env(safe-area-inset-bottom));
  display: flex;
  flex-direction: column;
  gap: var(--jf-space-1-5);
}
.pad__head { display: flex; align-items: center; justify-content: space-between; padding: 0 var(--jf-space-0-5); }
.pad__title { display: flex; flex-direction: column; font-size: var(--jf-text-lg); }
.pad__sub { font-size: var(--jf-text-sm); color: var(--jf-color-text-muted); }
.pad__display { font-size: 2.75rem; font-weight: 800; font-variant-numeric: tabular-nums; line-height: 1; }
.pad__display--empty { color: var(--jf-color-text-muted); }
.pad__keys {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  grid-auto-rows: 3.25rem;
  gap: var(--jf-space-1);
}
.pad__key {
  font: inherit;
  font-size: var(--jf-text-xl);
  font-weight: var(--jf-weight-semibold);
  background: var(--jf-color-ground);
  color: var(--jf-color-text);
  border: 1px solid var(--jf-color-border);
  border-radius: var(--jf-radius-md);
  cursor: pointer;
  touch-action: manipulation;
}
.pad__key:focus-visible { outline: var(--jf-focus-ring); outline-offset: 2px; }
.pad__key--light { background: var(--jf-color-card); font-size: var(--jf-text-sm); }
.pad__key--primary {
  grid-row: span 2;
  background: var(--jf-color-primary);
  color: var(--jf-color-on-primary);
  border: 0;
  font-size: var(--jf-text-lg);
}
.pad__key:disabled { opacity: 0.5; cursor: default; }
.pad__note {
  font-size: var(--jf-text-xs);
  color: var(--jf-color-text-muted);
  display: flex;
  align-items: center;
  text-align: center;
  line-height: 1.3;
}
</style>

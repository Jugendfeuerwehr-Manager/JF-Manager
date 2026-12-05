<template>
  <aside v-if="open" class="explainer" aria-labelledby="explainer-title">
    <header class="explainer__head">
      <h2 id="explainer-title">Was gehört wohin?</h2>
      <button type="button" class="explainer__close" aria-label="Hinweis ausblenden" @click="dismiss">
        <i class="pi pi-times" aria-hidden="true"></i>
      </button>
    </header>
    <div class="explainer__grid">
      <section :class="{ 'is-current': current === 'equipment' }">
        <h3><i class="pi pi-shield" aria-hidden="true"></i>Geräte &amp; PSA</h3>
        <p>Jedes Stück einzeln, mit Nummer oder Barcode und Prüfpflicht. Man will wissen, <strong>welches</strong> Stück jemand trägt oder wo es liegt – und wann es geprüft werden muss.</p>
        <p class="examples">Einsatzjacke Nr. 0175, Atemschutzmaske, Leiter, Sprungpolster, Funkgerät</p>
      </section>
      <section :class="{ 'is-current': current === 'clothing' }">
        <h3><i class="pi pi-box" aria-hidden="true"></i>Kleiderkammer</h3>
        <p>Mengen je Artikel und Größe. Es zählt, <strong>wie viele</strong> da sind, nicht welches Stück: ausgeben, zurücknehmen, bei der Inventur zählen.</p>
        <p class="examples">Jugend-T-Shirts, Poloshirts, Softshelljacken, Mützen</p>
      </section>
    </div>
  </aside>
</template>

<script setup lang="ts">
import { ref } from 'vue'

defineProps<{ current?: 'equipment' | 'clothing' }>()

const KEY = 'jf-equipment-explainer-hidden'
function readHidden() {
  try {
    return localStorage.getItem(KEY) === '1'
  } catch {
    return false
  }
}
const open = ref(!readHidden())
function dismiss() {
  open.value = false
  try {
    localStorage.setItem(KEY, '1')
  } catch {
    /* Ohne Speicher erscheint der Hinweis beim nächsten Mal wieder. */
  }
}
</script>

<style scoped>
.explainer { border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-lg); background: var(--jf-color-card); padding: var(--jf-space-2); display: grid; gap: var(--jf-space-1-5); }
.explainer__head { display: flex; align-items: center; justify-content: space-between; gap: var(--jf-space-1); }
.explainer__head h2 { margin: 0; font-size: var(--jf-text-md); }
.explainer__close { width: var(--jf-touch-target); height: var(--jf-touch-target); border: 0; background: transparent; color: var(--jf-color-text-muted); border-radius: var(--jf-radius-md); cursor: pointer; }
.explainer__close:hover { background: var(--surface-hover); }
.explainer__close:focus-visible { outline: var(--jf-focus-ring); }
.explainer__grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(15rem, 1fr)); gap: var(--jf-space-1-5); }
.explainer section { border-radius: var(--jf-radius-md); background: var(--jf-color-ground); padding: var(--jf-space-1-5); }
.explainer section.is-current { outline: 2px solid var(--jf-color-primary); outline-offset: -2px; }
.explainer h3 { margin: 0 0 var(--jf-space-0-5); font-size: var(--jf-text-sm); display: flex; align-items: center; gap: var(--jf-space-1); }
.explainer h3 i { color: var(--jf-color-primary); }
.explainer p { margin: 0; font-size: var(--jf-text-sm); line-height: 1.5; }
.explainer .examples { margin-top: var(--jf-space-0-5); color: var(--jf-color-text-muted); font-size: var(--jf-text-xs); }
</style>

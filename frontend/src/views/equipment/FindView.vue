<template>
  <div class="find">
    <header class="find__head">
      <Button icon="pi pi-arrow-left" text rounded severity="secondary" aria-label="Zurück zu den Prüffristen" @click="router.push({ name: 'equipment-due' })" />
      <h1>Stück finden</h1>
    </header>

    <form class="find__form" @submit.prevent="lookup(code)">
      <label class="code">
        <i class="pi pi-search" aria-hidden="true"></i>
        <input ref="input" v-model="code" type="search" inputmode="search" autocomplete="off" placeholder="Barcode, Nummer oder Name" aria-label="Barcode, Nummer oder Name" />
      </label>
      <Button type="submit" label="Suchen" :loading="busy" />
      <Button v-if="scanner.supported.value" type="button" :label="scanner.active.value ? 'Kamera aus' : 'Scannen'" icon="pi pi-camera" severity="secondary" @click="toggleScan" />
    </form>
    <p v-if="!scanner.supported.value" class="muted">Kamera-Scan wird von diesem Browser nicht unterstützt – Code eintippen oder einen Handscanner nutzen.</p>
    <Message v-if="scanner.error.value" severity="warn" :closable="false">{{ scanner.error.value }}</Message>

    <div v-show="scanner.active.value" class="camera">
      <video ref="video" muted playsinline aria-label="Kamerabild"></video>
      <span class="camera__frame" aria-hidden="true"></span>
      <p class="camera__hint">Barcode oder QR-Code ins Feld halten</p>
    </div>

    <StateView v-if="state" :kind="state" :title="stateTitle" :message="stateMessage" />

    <ul v-if="matches.length" class="matches" aria-label="Treffer">
      <li v-for="match in matches" :key="match.id">
        <button type="button" class="match" @click="open(match.id)">
          <span class="match__title">{{ match.name }} <span class="mono">{{ match.number }}</span></span>
          <span class="muted">{{ match.group.name }}<template v-if="match.place_label"> · {{ match.place_label }}</template></span>
        </button>
      </li>
    </ul>

    <section v-if="asset" class="card">
      <AssetDetailPanel :asset="asset">
        <template #actions><AssetActions :asset="asset" @changed="asset = $event" /></template>
      </AssetDetailPanel>
    </section>
  </div>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import Button from 'primevue/button'
import Message from 'primevue/message'
import StateView, { type StateKind } from '@/components/common/StateView.vue'
import AssetActions from '@/components/equipment/AssetActions.vue'
import AssetDetailPanel from '@/components/equipment/AssetDetailPanel.vue'
import { equipmentApi } from '@/api/equipment'
import { useBarcodeScanner } from '@/composables/useBarcodeScanner'
import type { Asset, AssetDetail } from '@/types/equipment'

const route = useRoute()
const router = useRouter()
const code = ref(typeof route.query.code === 'string' ? route.query.code : '')
const input = ref<HTMLInputElement | null>(null)
const video = ref<HTMLVideoElement | null>(null)
const asset = ref<AssetDetail | null>(null)
const matches = ref<Asset[]>([])
const busy = ref(false)
const state = ref<StateKind | null>(null)
const stateTitle = ref<string | undefined>()
const stateMessage = ref<string | undefined>()

const scanner = useBarcodeScanner(video, (value) => {
  code.value = value
  scanner.stop()
  void lookup(value)
})

function toggleScan() {
  if (scanner.active.value) scanner.stop()
  else void scanner.start()
}

async function lookup(value: string) {
  const text = value.trim()
  if (!text) return
  busy.value = true
  asset.value = null
  matches.value = []
  state.value = null
  void router.replace({ query: { code: text } })
  try {
    asset.value = (await equipmentApi.lookup(text)).data
  } catch {
    // Kein eindeutiger Code: als Suche über Bezeichnung, Nummer und Person weiterversuchen.
    try {
      const response = await equipmentApi.assets({ q: text, limit: 20 })
      matches.value = response.data.results
      const [only] = matches.value
      if (matches.value.length === 1 && only) await open(only.id)
      else if (!matches.value.length) {
        state.value = 'empty'
        stateTitle.value = 'Nichts gefunden'
        stateMessage.value = `Kein Stück passt zu „${text}“.`
      }
    } catch {
      state.value = 'error'
      stateTitle.value = undefined
      stateMessage.value = undefined
    }
  } finally {
    busy.value = false
  }
}

async function open(id: number) {
  matches.value = []
  asset.value = (await equipmentApi.asset(id)).data
}

onMounted(() => {
  if (code.value) void lookup(code.value)
  else input.value?.focus()
})
</script>

<style scoped>
.find { display: grid; grid-template-columns: minmax(0, 1fr); gap: var(--jf-space-2); max-width: 40rem; margin: 0 auto; padding-bottom: 6rem; }
.find__head { display: flex; align-items: center; gap: var(--jf-space-1); }
.find__head h1 { margin: 0; font-size: var(--jf-text-xl); }
.find__form { display: flex; flex-wrap: wrap; gap: var(--jf-space-1); }
.code { flex: 1 1 10rem; min-width: 0; display: flex; align-items: center; gap: var(--jf-space-1); min-height: 3rem; padding: 0 var(--jf-space-1-5); border: 1px solid var(--p-form-field-border-color); border-radius: var(--jf-radius-md); background: var(--p-form-field-background); color: var(--jf-color-text-muted); }
.code input { border: 0; background: transparent; color: var(--jf-color-text); font: inherit; font-size: var(--jf-text-lg); width: 100%; min-width: 0; }
.code input:focus { outline: 0; }
.code:focus-within { outline: var(--jf-focus-ring); outline-offset: 2px; }
.find__form :deep(.p-button) { min-height: 3rem; }
.muted { margin: 0; color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); }
.mono { font-family: ui-monospace, Consolas, monospace; color: var(--jf-color-text-muted); font-weight: var(--jf-weight-medium); }
.camera { position: relative; border-radius: var(--jf-radius-lg); overflow: hidden; background: var(--p-surface-950); aspect-ratio: 4 / 3; }
.camera video { width: 100%; height: 100%; object-fit: cover; display: block; }
.camera__frame { position: absolute; inset: 22% 12%; border: 3px solid var(--p-surface-0); border-radius: 16px; box-shadow: 0 0 0 999px var(--jf-color-backdrop); }
.camera__hint { position: absolute; left: 0; right: 0; bottom: var(--jf-space-1-5); margin: 0; text-align: center; color: var(--p-surface-0); font-size: var(--jf-text-sm); }
.matches { list-style: none; margin: 0; padding: 0; display: grid; gap: var(--jf-space-1); }
.match { width: 100%; display: grid; gap: 2px; min-height: 3.25rem; padding: var(--jf-space-1) var(--jf-space-1-5); border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-lg); background: var(--jf-color-card); color: var(--jf-color-text); font: inherit; text-align: left; cursor: pointer; }
.match:focus-visible { outline: var(--jf-focus-ring); outline-offset: 2px; }
.match__title { font-weight: var(--jf-weight-semibold); }
.card { padding: var(--jf-space-2); border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-lg); background: var(--jf-color-card); }
.card :deep(.asset__actions .p-button) { min-height: 3rem; }
</style>

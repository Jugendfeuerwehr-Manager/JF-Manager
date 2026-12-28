<template>
  <div class="find">
    <header class="find__head">
      <Button icon="pi pi-arrow-left" text rounded severity="secondary" aria-label="Zurück zu Geräte & PSA" @click="router.push({ name: 'equipment-overview' })" />
      <h1>{{ serial ? 'Serienprüfung' : 'Stück finden' }}</h1>
      <Button v-if="canCreate && !serial" class="find__new" label="Neu" icon="pi pi-plus" text @click="openCreate('')" />
      <Button
        v-if="canInspect"
        class="find__mode"
        :label="serial ? 'Beenden' : 'Serienprüfung'"
        :icon="serial ? 'pi pi-times' : 'pi pi-list-check'"
        :severity="serial ? 'secondary' : undefined"
        :outlined="!serial"
        @click="toggleSerial"
      />
    </header>

    <section v-if="serial" class="serial" aria-live="polite">
      <p v-if="!serialType" class="muted">Erstes Stück scannen und die Prüfart wählen – danach genügt je Stück ein Scan und ein Tipp.</p>
      <p v-else>
        <strong>{{ serialType.name }}</strong>
        <span class="muted"> · {{ serialDone.length }} erfasst</span>
        <Button label="Prüfart wechseln" text size="small" @click="serialType = null" />
      </p>
      <ul v-if="serialDone.length" class="serial__done">
        <li v-for="item in serialDone.slice(0, 5)" :key="item.key">
          <i class="pi" :class="item.passed ? 'pi-check-circle ok' : 'pi-exclamation-triangle bad'" aria-hidden="true"></i>
          {{ item.label }}
        </li>
      </ul>
    </section>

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
    <div v-if="state === 'empty' && canCreate && !serial && lastQuery" class="unknown">
      <Button :label="`Neues Stück mit „${lastQuery}“ anlegen`" icon="pi pi-plus" @click="openCreate(lastQuery)" />
      <span class="muted">Der Code wird als Barcode übernommen.</span>
    </div>
    <AssetSetDialog v-if="foundSet" :visible="true" :set-id="foundSet" @update:visible="(v: boolean) => { if (!v) foundSet = null }" />
    <AssetEditDialog v-if="createOpen" v-model:visible="createOpen" mode="new" :preset-barcode="createBarcode" @saved="onCreated" />

    <ul v-if="matches.length" class="matches" aria-label="Treffer">
      <li v-for="match in matches" :key="match.id">
        <button type="button" class="match" @click="open(match.id)">
          <span class="match__title">{{ match.name }} <span class="mono">{{ match.number }}</span></span>
          <span class="muted">{{ match.group.name }}<template v-if="match.place_label"> · {{ match.place_label }}</template></span>
        </button>
      </li>
    </ul>

    <section v-if="asset && serial" class="card serial__card">
      <p class="serial__title"><strong>{{ asset.name }}</strong> <span class="mono">{{ asset.number }}</span><span class="muted"> · {{ asset.place_label || asset.group.name }}</span></p>
      <template v-if="!asset.may?.inspect">
        <Message severity="warn" :closable="false">Für dieses Stück fehlt das Recht „Prüfen“ (Gerätegruppe {{ asset.group.name }}).</Message>
      </template>
      <template v-else-if="!serialType">
        <label class="field">
          <span>Prüfart für die Serie</span>
          <Select v-model="serialTypeId" :options="serialTypes" option-value="id" option-label="name" placeholder="Prüfart wählen" />
        </label>
        <Button label="Prüfart übernehmen" :disabled="!serialTypeId" @click="serialType = serialTypes.find((t) => t.id === serialTypeId) ?? null" />
      </template>
      <template v-else-if="!serialTypeFits">
        <Message severity="warn" :closable="false">„{{ serialType.name }}“ gibt es für {{ asset.group.name }} nicht.</Message>
      </template>
      <div v-else class="serial__buttons">
        <Button label="Bestanden" icon="pi pi-check" size="large" :loading="busy" @click="recordPassed" />
        <Button label="Mängel …" icon="pi pi-exclamation-triangle" size="large" severity="danger" outlined @click="dialogOpen = true" />
      </div>
      <InspectDialog v-if="dialogOpen" v-model:visible="dialogOpen" :asset="asset" :preset-code="serialType?.code" @recorded="onSerialRecorded" />
    </section>

    <section v-else-if="asset" class="card">
      <AssetDetailPanel :asset="asset">
        <template #actions><AssetActions :asset="asset" @changed="asset = $event" /></template>
      </AssetDetailPanel>
    </section>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import Button from 'primevue/button'
import Message from 'primevue/message'
import Select from 'primevue/select'
import { useToast } from 'primevue/usetoast'
import InspectDialog from '@/components/equipment/InspectDialog.vue'
import { useAuthStore } from '@/stores/auth'
import { getApiErrorMessage } from '@/utils/apiError'
import { requiredPoints } from '@/utils/inspectionChecks'
import StateView, { type StateKind } from '@/components/common/StateView.vue'
import AssetActions from '@/components/equipment/AssetActions.vue'
import AssetDetailPanel from '@/components/equipment/AssetDetailPanel.vue'
import AssetEditDialog from '@/components/equipment/AssetEditDialog.vue'
import AssetSetDialog from '@/components/equipment/AssetSetDialog.vue'
import { equipmentApi } from '@/api/equipment'
import { useBarcodeScanner } from '@/composables/useBarcodeScanner'
import type { Asset, AssetDetail, Inspection, InspectionTypeOption } from '@/types/equipment'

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
const lastLookup = ref('')
const foundSet = ref<number | null>(null)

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
  code.value = text
  lastLookup.value = text
  void router.replace({ query: { code: text } })
  try {
    asset.value = (await equipmentApi.lookup(text)).data
  } catch {
    // Barcode eines Sets? Dann das Set öffnen.
    try {
      foundSet.value = (await equipmentApi.setLookup(text)).data.id
      busy.value = false
      return
    } catch {
      foundSet.value = null
    }
    // Kein eindeutiger Code: als Suche über Bezeichnung, Nummer und Person weiterversuchen.
    try {
      const response = await equipmentApi.assets({ q: text, limit: 20 })
      matches.value = response.data.results
      const [only] = matches.value
      if (matches.value.length === 1 && only) await open(only.id)
      else if (!matches.value.length) {
        lastQuery.value = text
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

// --- Neues Stück (Phase H): auch direkt aus einem unbekannten Scan ---------------------------------
const lastQuery = ref('')
const createOpen = ref(false)
const createBarcode = ref('')
const canCreate = computed(() => auth.hasPerm('equipment.add_asset'))

function openCreate(barcode: string) {
  createBarcode.value = barcode
  createOpen.value = true
}
function onCreated(created: AssetDetail) {
  state.value = null
  matches.value = []
  asset.value = created
}

// --- Serienprüfung: Prüfart einmal wählen, dann je Stück scannen + ein Tipp -------------------------
const auth = useAuthStore()
const toast = useToast()
const canInspect = computed(() => auth.hasPerm('equipment.add_assetinspection'))
const serial = ref(route.query.serie === '1' && canInspect.value)
const serialType = ref<InspectionTypeOption | null>(null)
const serialTypes = ref<InspectionTypeOption[]>([])
const serialTypeId = ref<number | null>(null)
const serialDone = ref<{ key: string; label: string; passed: boolean }[]>([])
const dialogOpen = ref(false)
const currentTypes = ref<InspectionTypeOption[]>([])
const serialTypeFits = computed(() => !!serialType.value && currentTypes.value.some((t) => t.code.toUpperCase() === serialType.value!.code.toUpperCase()))

function toggleSerial() {
  serial.value = !serial.value
  serialType.value = null
  serialDone.value = []
  if (!serial.value) scanner.stop()
}

watch(asset, async (value) => {
  currentTypes.value = []
  if (!serial.value || !value) return
  currentTypes.value = (await equipmentApi.inspectionTypes(value.id)).data
  if (!serialType.value) {
    serialTypes.value = currentTypes.value
    serialTypeId.value = currentTypes.value[0]?.id ?? null
  }
})

function next(label: string, passed: boolean) {
  serialDone.value = [{ key: `${Date.now()}`, label, passed }, ...serialDone.value]
  asset.value = null
  code.value = ''
  if (scanner.supported.value) void scanner.start()
  else input.value?.focus()
}

async function recordPassed() {
  if (!asset.value || !serialType.value) return
  const type = currentTypes.value.find((t) => t.code.toUpperCase() === serialType.value!.code.toUpperCase())
  if (!type) return
  if (requiredPoints(type.checklist).length) {
    dialogOpen.value = true // Prüfart mit Messwerten: „Bestanden“ braucht die Werte
    return
  }
  busy.value = true
  try {
    await equipmentApi.inspect(asset.value.id, { type: type.id, date: new Date().toISOString().slice(0, 10), result: 'passed' })
    next(`${asset.value.name} ${asset.value.number}`, true)
  } catch (error) {
    toast.add({ severity: 'error', summary: 'Nicht gespeichert', detail: getApiErrorMessage(error, 'Bitte erneut versuchen.'), life: 8000 })
  } finally {
    busy.value = false
  }
}

function onSerialRecorded(updated: AssetDetail & { recorded: Inspection }) {
  const passed = updated.recorded.result === 'passed'
  next(`${updated.name} ${updated.number}${passed ? '' : ' (Mängel)'}`, passed)
}

onMounted(() => {
  if (code.value) void lookup(code.value)
  else if (route.query.camera === '1' && scanner.supported.value) void scanner.start() // Scan-Knopf in der Kopfleiste
  else input.value?.focus()
})
// Handscanner am PC (globale Erkennung) oder erneuter Scan-Knopf, während die Seite offen ist
watch(
  () => [route.query.code, route.query.camera, route.query.scan],
  ([nextCode, camera]) => {
    if (typeof nextCode === 'string' && nextCode && nextCode !== lastLookup.value) void lookup(nextCode)
    else if (camera === '1' && scanner.supported.value && !scanner.active.value) void scanner.start()
  }
)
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
.find__new { margin-left: auto; }
.find__new + .find__mode { margin-left: 0; }
.find__mode { margin-left: auto; }
.unknown { display: grid; justify-items: center; gap: var(--jf-space-1); text-align: center; }
.serial { display: grid; gap: var(--jf-space-1); padding: var(--jf-space-1-5) var(--jf-space-2); border: 1px solid var(--jf-color-primary); border-radius: var(--jf-radius-lg); background: var(--jf-color-selected); }
.serial p { margin: 0; display: flex; flex-wrap: wrap; align-items: center; gap: var(--jf-space-1); }
.serial__done { list-style: none; margin: 0; padding: 0; display: grid; gap: 2px; font-size: var(--jf-text-sm); }
.serial__card { display: grid; gap: var(--jf-space-1-5); }
.serial__title { margin: 0; font-size: var(--jf-text-lg); }
.serial__buttons { display: grid; grid-template-columns: 1fr 1fr; gap: var(--jf-space-1); }
.serial__buttons :deep(.p-button) { min-height: 3.5rem; }
.field { display: grid; gap: 4px; font-size: var(--jf-text-sm); font-weight: var(--jf-weight-semibold); }
.field :deep(.p-select) { width: 100%; }
.ok { color: var(--jf-color-success); }
.bad { color: var(--jf-color-danger); }
</style>

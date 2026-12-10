<template>
  <div class="labels-page">
    <header class="head no-print">
      <div>
        <h1>Etiketten drucken</h1>
        <p class="muted">{{ labels.length }} {{ labels.length === 1 ? 'Etikett' : 'Etiketten' }} · der QR-Code lässt sich mit dem Scanner oder der Handykamera lesen und öffnet das Stück (bzw. das Set).</p>
      </div>
      <div class="controls">
        <label class="field"><span>Format</span>
          <Select v-model="format" :options="formats" option-label="label" option-value="key" />
        </label>
        <label v-if="currentFormat.sheet" class="field"><span>Erstes freies Feld</span>
          <InputNumber v-model="skip" :min="1" :max="currentFormat.perPage" show-buttons input-class="skip" />
        </label>
        <Button label="Drucken" icon="pi pi-print" :disabled="!labels.length" @click="print" />
      </div>
    </header>

    <StateView v-if="state" :kind="state" />
    <div v-else class="sheet" :class="`sheet--${format}`" :style="sheetStyle">
      <div v-for="n in currentFormat.sheet ? skip - 1 : 0" :key="`skip-${n}`" class="label label--empty" aria-hidden="true"></div>
      <div v-for="item in labels" :key="item.key" class="label">
        <img v-if="qr[item.key]" :src="qr[item.key]" :alt="`QR-Code ${item.code}`" class="label__qr" />
        <div class="label__text">
          <strong class="label__title">{{ item.title }}</strong>
          <span class="label__code">{{ item.code }}</span>
          <span v-if="item.detail" class="label__detail">{{ item.detail }}</span>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import QRCode from 'qrcode'
import Button from 'primevue/button'
import InputNumber from 'primevue/inputnumber'
import Select from 'primevue/select'
import StateView, { stateForError, type StateKind } from '@/components/common/StateView.vue'
import { equipmentApi } from '@/api/equipment'
import { classifyApiError } from '@/utils/apiError'
import type { Asset } from '@/types/equipment'

interface Label { key: string; code: string; title: string; detail: string }

type FormatKey = 'roll62' | 'roll38' | 'a4_3x8' | 'a4_4x12'
interface LabelFormat { key: FormatKey; label: string; w: number; h: number; sheet: boolean; cols: number; perPage: number }

/** Gängige Formate: Endlos-Etiketten für Etikettendrucker und A4-Bögen (Maße in mm). */
const formats: LabelFormat[] = [
  { key: 'roll62', label: 'Etikettendrucker 62 × 29 mm', w: 62, h: 29, sheet: false, cols: 1, perPage: 1 },
  { key: 'roll38', label: 'Etikettendrucker 38 × 23 mm', w: 38, h: 23, sheet: false, cols: 1, perPage: 1 },
  { key: 'a4_3x8', label: 'A4-Bogen 3 × 8 (70 × 37 mm)', w: 70, h: 37, sheet: true, cols: 3, perPage: 24 },
  { key: 'a4_4x12', label: 'A4-Bogen 4 × 12 (48,5 × 25,4 mm)', w: 48.5, h: 25.4, sheet: true, cols: 4, perPage: 48 },
]

const route = useRoute()
const state = ref<StateKind | null>('loading')
const labels = ref<Label[]>([])
const qr = ref<Record<string, string>>({})
const format = ref<FormatKey>(readFormat())
const skip = ref(1)
const currentFormat = computed<LabelFormat>(() => formats.find((f) => f.key === format.value) ?? formats[0]!)
const sheetStyle = computed(() => ({ '--label-w': `${currentFormat.value.w}mm`, '--label-h': `${currentFormat.value.h}mm`, '--cols': String(currentFormat.value.cols) }))

function readFormat(): FormatKey {
  try {
    const saved = localStorage.getItem('jf.labels.format')
    if (saved && formats.some((f) => f.key === saved)) return saved as FormatKey
  } catch { /* ohne Speicher: Standard */ }
  return 'roll62'
}
watch(format, (value) => {
  try { localStorage.setItem('jf.labels.format', value) } catch { /* egal */ }
})

/** Was der Scanner liest: Barcode des Stücks, sonst „GRUPPE-Nummer“ (beides findet die Suche). */
function assetLabel(a: Asset): Label {
  const number = [a.group.code, a.number].filter(Boolean).join('-')
  return {
    key: `a${a.id}`,
    code: a.barcode || number,
    title: a.name,
    detail: [a.barcode ? number : '', a.size ? `Gr. ${a.size}` : '', a.serial_number ? `SN ${a.serial_number}` : ''].filter(Boolean).join(' · '),
  }
}

function print() {
  window.print()
}

onMounted(async () => {
  try {
    const ids = typeof route.query.ids === 'string' ? route.query.ids : ''
    const setIds = typeof route.query.sets === 'string' ? route.query.sets.split(',').map(Number).filter(Boolean) : []
    const result: Label[] = []
    for (const id of setIds) {
      const { data } = await equipmentApi.set(id)
      if (data.barcode) result.push({ key: `s${data.id}`, code: data.barcode, title: `Set: ${data.name}`, detail: `${data.members.length} Teile` })
    }
    if (ids) {
      const { data } = await equipmentApi.assets({ ids, limit: 500, include_retired: '1' })
      const order = ids.split(',').map(Number)
      result.push(...[...data.results].sort((a, b) => order.indexOf(a.id) - order.indexOf(b.id)).map(assetLabel))
    }
    labels.value = result
    const images: Record<string, string> = {}
    for (const item of result) images[item.key] = await QRCode.toDataURL(item.code, { margin: 0, width: 240, errorCorrectionLevel: 'M' })
    qr.value = images
    state.value = result.length ? null : 'empty'
  } catch (error) {
    state.value = stateForError(classifyApiError(error))
  }
})
</script>

<style scoped>
.labels-page { display: grid; gap: var(--jf-space-2); }
.head { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: flex-end; gap: var(--jf-space-2); }
h1 { margin: 0; font-size: var(--jf-text-xl); }
.muted { margin: 0; color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); }
.controls { display: flex; flex-wrap: wrap; align-items: flex-end; gap: var(--jf-space-1); }
.field { display: grid; gap: 4px; font-size: var(--jf-text-sm); font-weight: var(--jf-weight-semibold); }
.field :deep(.skip) { width: 4rem; }
.sheet { display: grid; grid-template-columns: repeat(var(--cols), var(--label-w)); gap: 2mm; justify-content: start; }
/* Etiketten sind Papier: immer schwarz auf weiß, auch im dunklen Design (sonst druckt der QR-Code nicht lesbar). */
.label { box-sizing: border-box; width: var(--label-w); height: var(--label-h); display: flex; align-items: center; gap: 2mm; padding: 1.5mm 2mm; overflow: hidden; background: white; color: black; border: 1px dashed silver; border-radius: 1mm; break-inside: avoid; }
.label--empty { border-color: transparent; }
.label__qr { height: calc(var(--label-h) - 3mm); width: auto; aspect-ratio: 1; flex: none; image-rendering: pixelated; }
.label__text { display: grid; gap: 0.5mm; min-width: 0; line-height: 1.15; }
.label__title { font-size: 9pt; overflow: hidden; display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; }
.label__code { font-family: ui-monospace, Consolas, monospace; font-size: 8.5pt; font-weight: 700; }
.label__detail { font-size: 7pt; overflow: hidden; white-space: nowrap; text-overflow: ellipsis; }
.sheet--roll38 .label__title { font-size: 7.5pt; -webkit-line-clamp: 1; }
.sheet--roll38 .label__detail { display: none; }
@media print {
  .no-print { display: none !important; }
  .labels-page { gap: 0; }
  .label { border: 0; border-radius: 0; }
  .sheet--roll62, .sheet--roll38 { display: block; }
  .sheet--roll62 .label, .sheet--roll38 .label { break-after: page; }
  .sheet--a4_3x8, .sheet--a4_4x12 { gap: 0; }
}
</style>

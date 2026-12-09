<template>
  <div class="ret">
    <RouterLink :to="{ name: 'workshops' }" class="back"><i class="pi pi-arrow-left" aria-hidden="true"></i> Werkstätten</RouterLink>
    <h1>Rücklauf nach dem Einsatz</h1>
    <p class="muted">Stücke scannen oder Nummer eingeben. Beim Übergeben landet jedes Stück in der Werkstatt, die dafür zuständig ist.</p>

    <label class="field"><span>Anlass</span><InputText v-model="title" maxlength="120" placeholder="z. B. Einsatz 07.12. LF 8/6" /></label>
    <label class="scan">
      <i class="pi pi-qrcode" aria-hidden="true"></i>
      <span class="sr-only">Stück scannen</span>
      <input ref="input" v-model="code" type="search" placeholder="Barcode, Nummer …" autocomplete="off" @keydown.enter.prevent="add" />
      <Button label="Hinzufügen" size="small" :disabled="!code.trim()" @click="add" />
    </label>

    <ul class="list" aria-label="Gescannte Stücke">
      <li v-for="item in items" :key="item.id" class="item">
        <span class="item__text">
          <span class="item__name">{{ item.name }}</span>
          <span class="mono">{{ [item.group, item.number].filter(Boolean).join('-') }}</span>
        </span>
        <span v-if="item.result" class="chip" :class="item.result.status === 'done' ? 'chip--ok' : 'chip--err'">{{ item.result.status === 'done' ? `→ ${item.result.workshop}` : item.result.error }}</span>
        <Button v-else icon="pi pi-times" text rounded size="small" severity="secondary" :aria-label="`${item.name} entfernen`" @click="items = items.filter((i) => i.id !== item.id)" />
      </li>
      <li v-if="!items.length" class="muted">Noch nichts gescannt.</li>
    </ul>

    <Button :label="`An die Werkstätten übergeben (${pending})`" icon="pi pi-send" :disabled="!pending" :loading="busy" class="send" @click="handover" />
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'
import Button from 'primevue/button'
import InputText from 'primevue/inputtext'
import { useToast } from 'primevue/usetoast'
import { equipmentApi } from '@/api/equipment'
import { getApiErrorMessage } from '@/utils/apiError'

type Item = { id: number; name: string; number: string; group: string; result?: { status: 'done' | 'error'; workshop?: string; error?: string } }
const toast = useToast()
const code = ref('')
const title = ref('')
const items = ref<Item[]>([])
const busy = ref(false)
const input = ref<HTMLInputElement | null>(null)
const pending = computed(() => items.value.filter((i) => !i.result).length)

async function add() {
  const value = code.value.trim()
  if (!value) return
  try {
    const asset = (await equipmentApi.lookup(value)).data
    if (!items.value.some((i) => i.id === asset.id)) items.value.unshift({ id: asset.id, name: asset.name, number: asset.number, group: asset.group.code })
    code.value = ''
  } catch (error) {
    toast.add({ severity: 'warn', summary: 'Nicht gefunden', detail: getApiErrorMessage(error, value), life: 3000 })
  } finally {
    input.value?.focus()
  }
}

async function handover() {
  const open = items.value.filter((i) => !i.result)
  busy.value = true
  try {
    const { data } = await equipmentApi.intake(open.map((i) => i.id), undefined, title.value.trim() || 'Rücklauf')
    for (const r of data.results) {
      const item = items.value.find((i) => i.id === r.asset)
      if (item) item.result = { status: r.status, workshop: r.workshop, error: r.error }
    }
    toast.add({ severity: data.done === open.length ? 'success' : 'warn', summary: `${data.done} von ${open.length} übergeben`, life: 3000 })
  } catch (error) {
    toast.add({ severity: 'error', summary: 'Nicht übergeben', detail: getApiErrorMessage(error, 'Bitte erneut versuchen.'), life: 5000 })
  } finally {
    busy.value = false
  }
}

onMounted(() => input.value?.focus())
</script>

<style scoped>
.ret { display: grid; gap: var(--jf-space-1-5); max-width: 36rem; }
.back { display: inline-flex; align-items: center; gap: var(--jf-space-1); font-size: var(--jf-text-sm); }
h1 { margin: 0; font-size: var(--jf-text-2xl, 1.6rem); }
.muted { margin: 0; color: var(--jf-color-text-muted); font-size: var(--jf-text-sm); }
.field { display: grid; gap: 4px; font-size: var(--jf-text-sm); font-weight: var(--jf-weight-semibold); }
.field :deep(input) { width: 100%; }
.scan { display: flex; align-items: center; gap: var(--jf-space-1); min-height: 3rem; padding: 0 var(--jf-space-1) 0 var(--jf-space-1-5); border: 2px solid var(--jf-color-primary); border-radius: var(--jf-radius-md); background: var(--jf-color-card); color: var(--jf-color-primary); }
.scan input { flex: 1; min-width: 0; border: 0; background: transparent; color: var(--jf-color-text); font: inherit; font-size: 1rem; }
.scan input:focus { outline: 0; }
.scan:focus-within { outline: var(--jf-focus-ring); outline-offset: 2px; }
.list { list-style: none; margin: 0; padding: 0; display: grid; gap: var(--jf-space-1); }
.item { display: flex; align-items: center; gap: var(--jf-space-1); padding: var(--jf-space-1) var(--jf-space-1-5); border: 1px solid var(--jf-color-border); border-radius: var(--jf-radius-md); background: var(--jf-color-card); }
.item__text { flex: 1; display: grid; min-width: 0; }
.item__name { font-weight: var(--jf-weight-semibold); font-size: var(--jf-text-sm); }
.mono { font-family: ui-monospace, Consolas, monospace; font-size: var(--jf-text-xs); color: var(--jf-color-text-muted); }
.chip { font-size: var(--jf-text-xs); font-weight: var(--jf-weight-bold); padding: 2px 8px; border-radius: 999px; }
.chip--ok { background: var(--jf-color-success-surface); color: var(--jf-color-success); }
.chip--err { background: var(--jf-color-danger-surface); color: var(--jf-color-danger); }
.send { min-height: 3rem; }
.sr-only { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); }
</style>

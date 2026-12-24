<template>
  <div class="view-menu">
    <Button
      class="view-menu__button"
      severity="secondary"
      outlined
      aria-haspopup="menu"
      :aria-label="`Ansicht: ${current?.name ?? 'Standard'}${changed ? ', geändert' : ''}`"
      @click="menu?.toggle($event)"
    >
      <i :class="current?.icon ?? 'pi pi-table'" aria-hidden="true"></i>
      <span class="view-menu__name">{{ current?.name ?? 'Standard' }}</span>
      <span v-if="changed" class="view-menu__changed" title="geändert">geändert</span>
      <i class="pi pi-chevron-down" aria-hidden="true"></i>
    </Button>
    <Menu ref="menu" :model="items" popup class="view-menu__popup" />

    <Dialog v-model:visible="dialogOpen" modal :draggable="false" :header="renaming ? 'Ansicht umbenennen' : 'Ansicht speichern'" :style="{ width: 'min(26rem, 92vw)' }">
      <form id="member-view-form" class="view-menu__form" @submit.prevent="submit">
        <label for="member-view-name">Name</label>
        <InputText id="member-view-name" v-model="name" maxlength="60" autocomplete="off" autofocus fluid placeholder="z. B. Übungsabend Mittwoch" :invalid="!!error" />
        <small v-if="error" class="view-menu__error" role="alert">{{ error }}</small>
        <small v-if="!renaming">Gespeichert werden Spalten, Reihenfolge, Filter und Sortierung, aber keine Suchtexte. Nur du siehst diese Ansicht.</small>
      </form>
      <template #footer>
        <Button label="Abbrechen" severity="secondary" outlined @click="dialogOpen = false" />
        <Button type="submit" form="member-view-form" label="Speichern" :loading="saving" :disabled="!name.trim()" />
      </template>
    </Dialog>
  </div>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import Button from 'primevue/button'
import Dialog from 'primevue/dialog'
import InputText from 'primevue/inputtext'
import Menu from 'primevue/menu'
import type { MenuItem } from 'primevue/menuitem'
import type { MemberTableView } from '@/types/memberTable'

interface Props {
  views: MemberTableView[]
  current: MemberTableView | undefined
  changed: boolean
  saving: boolean
  error: string | null
}

const props = defineProps<Props>()
const emit = defineEmits<{
  select: [key: string]
  /** `done` closes the dialog once the server accepted the name. */
  create: [name: string, done: () => void]
  rename: [name: string, done: () => void]
  overwrite: []
  remove: []
  'clear-error': []
}>()

const menu = ref<InstanceType<typeof Menu> | null>(null)
const dialogOpen = ref(false)
const renaming = ref(false)
const name = ref('')

function entry(view: MemberTableView): MenuItem {
  const active = view.key === props.current?.key
  return {
    label: active ? `${view.name} (aktiv)` : view.name,
    icon: active ? 'pi pi-check' : view.icon,
    command: () => emit('select', view.key),
  }
}

const items = computed<MenuItem[]>(() => {
  const own = props.views.filter((view) => !view.builtIn)
  const actions: MenuItem[] = []
  if (props.changed) actions.push({ label: 'Änderungen verwerfen', icon: 'pi pi-undo', command: () => emit('select', props.current?.key ?? 'standard') })
  if (props.current && !props.current.builtIn) {
    if (props.changed) actions.push({ label: `„${props.current.name}“ aktualisieren`, icon: 'pi pi-save', command: () => emit('overwrite') })
    actions.push({ label: 'Umbenennen …', icon: 'pi pi-pencil', command: () => open(true) })
    actions.push({ label: 'Löschen …', icon: 'pi pi-trash', command: () => emit('remove') })
  }
  actions.push({ label: 'Als neue Ansicht speichern …', icon: 'pi pi-plus', command: () => open(false) })
  return [
    { label: 'Vorlagen', items: props.views.filter((view) => view.builtIn).map(entry) },
    ...(own.length ? [{ label: 'Meine Ansichten', items: own.map(entry) }] : []),
    { separator: true },
    ...actions,
  ]
})

function open(rename: boolean) {
  emit('clear-error')
  renaming.value = rename
  name.value = rename ? (props.current?.name ?? '') : ''
  dialogOpen.value = true
}

function submit() {
  const value = name.value.trim()
  if (!value) return
  const done = () => { dialogOpen.value = false }
  if (renaming.value) emit('rename', value, done)
  else emit('create', value, done)
}
</script>

<style scoped>
.view-menu {
  min-width: 0;
}

.view-menu__button {
  max-width: 100%;
  min-height: var(--jf-touch-target);
}

.view-menu__name {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.view-menu__changed {
  padding: 0 var(--jf-space-0-5);
  border-radius: var(--jf-radius-sm);
  background: var(--jf-color-selected);
  color: var(--jf-color-selected-text);
  font-size: var(--jf-text-xs);
}

.view-menu__form {
  display: flex;
  flex-direction: column;
  gap: var(--jf-space-1);
}

.view-menu__form label {
  font-weight: var(--jf-weight-medium);
}

.view-menu__form small {
  color: var(--jf-color-text-muted);
}

.view-menu__form .view-menu__error {
  color: var(--jf-color-danger);
}

@media (max-width: 767px) {
  .view-menu__button {
    width: 100%;
  }

  .view-menu__name {
    flex: 1;
    text-align: left;
  }

  /* A dot leaves room for the name; the button's label says "geändert". */
  .view-menu__changed {
    flex: none;
    width: 10px;
    height: 10px;
    padding: 0;
    overflow: hidden;
    border-radius: 999px;
    background: var(--jf-color-primary);
    color: transparent;
  }
}
</style>

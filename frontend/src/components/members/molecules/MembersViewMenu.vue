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
    <Button v-if="changed" label="Speichern" icon="pi pi-save" severity="secondary" text class="view-menu__save" aria-label="Ansicht speichern" @click="open(false)" />
    <Menu ref="menu" :model="items" popup class="view-menu__popup" />

    <AppDialog kind="short" v-model:visible="dialogOpen" :header="renaming ? 'Ansicht umbenennen' : 'Ansicht speichern'" :style="{ width: 'min(26rem, 92vw)' }">
      <div v-if="!renaming && changed && canChange" class="view-menu__overwrite">
        <Button :label="overwriteLabel" icon="pi pi-save" fluid :loading="saving" @click="overwrite" />
        <span>oder als neue Ansicht</span>
      </div>
      <form id="member-view-form" class="view-menu__form" @submit.prevent="submit">
        <label for="member-view-name">Name</label>
        <InputText id="member-view-name" v-model="name" maxlength="60" autocomplete="off" :autofocus="renaming || !canChange" fluid placeholder="z. B. Übungsabend Mittwoch" :invalid="!!error" />
        <small v-if="error" class="view-menu__error" role="alert">{{ error }}</small>
        <label v-if="!renaming && canShare" class="view-menu__share">
          <Checkbox v-model="shared" binary input-id="member-view-shared" />
          <span>Für alle in {{ scopeName }} freigeben</span>
        </label>
        <small v-if="!renaming">Gespeichert werden Spalten, Reihenfolge, Filter und Sortierung, aber keine Suchtexte. {{ shared && canShare ? 'Alle sehen die Ansicht, aber nur Mitglieder und Angaben, für die sie das Recht haben.' : 'Nur du siehst diese Ansicht.' }}</small>
      </form>
      <template #footer>
        <Button label="Abbrechen" severity="secondary" outlined @click="dialogOpen = false" />
        <Button type="submit" form="member-view-form" label="Speichern" :loading="saving" :disabled="!name.trim()" />
      </template>
    </AppDialog>
  </div>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import Button from 'primevue/button'
import Checkbox from 'primevue/checkbox'
import AppDialog from '@/components/common/AppDialog.vue'
import InputText from 'primevue/inputtext'
import Menu from 'primevue/menu'
import type { MenuItem } from 'primevue/menuitem'
import type { MemberTableView } from '@/types/memberTable'

interface Props {
  views: MemberTableView[]
  current: MemberTableView | undefined
  changed: boolean
  saving: boolean
  /** May share views here and change shared ones. */
  canShare: boolean
  /** Who sees a shared view, e.g. „Mitte“. */
  scopeName: string
  error: string | null
}

const props = defineProps<Props>()
const emit = defineEmits<{
  select: [key: string]
  /** `done` closes the dialog once the server accepted the name. */
  create: [name: string, shared: boolean, done: () => void]
  rename: [name: string, done: () => void]
  overwrite: [done: () => void]
  share: [shared: boolean]
  remove: []
  'clear-error': []
}>()

const menu = ref<InstanceType<typeof Menu> | null>(null)
const dialogOpen = ref(false)
const renaming = ref(false)
const name = ref('')
const shared = ref(false)

const canChange = computed(() => !!props.current && !props.current.builtIn && (!props.current.shared || props.canShare))
const overwriteLabel = computed(() => `„${props.current?.name}“ ${props.current?.shared ? 'für alle ' : ''}aktualisieren`)

function entry(view: MemberTableView): MenuItem {
  const active = view.key === props.current?.key
  return {
    label: active ? `${view.name} (aktiv)` : view.name,
    icon: active ? 'pi pi-check' : view.icon,
    command: () => emit('select', view.key),
  }
}

const items = computed<MenuItem[]>(() => {
  const own = props.views.filter((view) => !view.builtIn && !view.shared)
  const forAll = props.views.filter((view) => view.shared)
  const actions: MenuItem[] = []
  if (props.changed) actions.push({ label: 'Änderungen verwerfen', icon: 'pi pi-undo', command: () => emit('select', props.current?.key ?? 'standard') })
  if (props.current && canChange.value) {
    if (props.changed) actions.push({ label: overwriteLabel.value, icon: 'pi pi-save', command: overwrite })
    actions.push({ label: 'Umbenennen …', icon: 'pi pi-pencil', command: () => open(true) })
    if (props.canShare) {
      const isShared = props.current.shared
      actions.push({
        label: isShared ? 'Nur noch für mich' : `Für alle in ${props.scopeName} freigeben`,
        icon: isShared ? 'pi pi-lock' : 'pi pi-share-alt',
        command: () => emit('share', !isShared),
      })
    }
    actions.push({ label: 'Löschen …', icon: 'pi pi-trash', command: () => emit('remove') })
  }
  actions.push({ label: 'Als neue Ansicht speichern …', icon: 'pi pi-plus', command: () => open(false) })
  return [
    { label: 'Vorlagen', items: props.views.filter((view) => view.builtIn).map(entry) },
    ...(forAll.length ? [{ label: `Für alle in ${props.scopeName}`, items: forAll.map(entry) }] : []),
    ...(own.length ? [{ label: 'Meine Ansichten', items: own.map(entry) }] : []),
    { separator: true },
    ...actions,
  ]
})

function open(rename: boolean) {
  emit('clear-error')
  renaming.value = rename
  shared.value = false
  name.value = rename ? (props.current?.name ?? '') : ''
  dialogOpen.value = true
}

function overwrite() {
  emit('overwrite', () => { dialogOpen.value = false })
}

function submit() {
  const value = name.value.trim()
  if (!value) return
  const done = () => { dialogOpen.value = false }
  if (renaming.value) emit('rename', value, done)
  else emit('create', value, props.canShare && shared.value, done)
}
</script>

<style scoped>
.view-menu {
  display: flex;
  align-items: center;
  gap: var(--jf-space-0-5);
  min-width: 0;
}

.view-menu__save {
  flex: none;
  min-height: var(--jf-touch-target);
}

.view-menu__overwrite {
  display: flex;
  flex-direction: column;
  gap: var(--jf-space-1);
  margin-bottom: var(--jf-space-1);
  color: var(--jf-color-text-muted);
  font-size: var(--jf-text-sm);
}

.view-menu__share {
  display: flex;
  align-items: center;
  gap: var(--jf-space-1);
  min-height: var(--jf-touch-target);
  cursor: pointer;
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
    flex: 1;
    min-width: 0;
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

<style>
.view-menu__popup.p-menu { max-width: min(24rem, 94vw); max-height: 70dvh; overflow-y: auto; }
</style>

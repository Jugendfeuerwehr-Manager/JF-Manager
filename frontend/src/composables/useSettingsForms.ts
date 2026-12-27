import { computed, nextTick, onBeforeUnmount, shallowReactive, watch, type Ref } from 'vue'

type Text = string | (() => string)

export interface SettingsFormEntry {
  /** Named in the save bar, e.g. "Übliche Zeiten". */
  title: Text
  /** The single changes, if the page can name them. */
  items?: () => string[]
  dirty: () => boolean
  saving: () => boolean
  /** Something is missing, so saving is not possible yet. */
  blocked?: () => boolean
  /** Resolves to false when a value is not valid and nothing was sent. */
  save: () => boolean | Promise<unknown>
  reset: () => void
}

/** Changes on the open settings page; the one save bar in SettingsLayout serves all of them. */
const entries = shallowReactive(new Set<SettingsFormEntry>())

/** Hand changes over to the shared save bar for as long as the component is on the page. */
export function useSettingsChanges(entry: SettingsFormEntry) {
  entries.add(entry)
  onBeforeUnmount(() => { entries.delete(entry) })
}

/** The same for a plain form: its own submit handler checks and saves the values. */
export function useSettingsForm({ form, ...entry }: Omit<SettingsFormEntry, 'save'> & { form: Ref<HTMLFormElement | null> }) {
  function save(): boolean {
    if (!form.value) return false
    if (!form.value.checkValidity()) {
      form.value.reportValidity()
      return false
    }
    form.value.requestSubmit()
    return true
  }
  useSettingsChanges({ ...entry, save })
}

function settled(entry: SettingsFormEntry): Promise<void> {
  if (!entry.saving()) return Promise.resolve()
  return new Promise((resolve) => {
    const stop = watch(entry.saving, (saving) => {
      if (saving) return
      stop()
      resolve()
    })
  })
}

const textOf = (text: Text) => (typeof text === 'string' ? text : text())

export function useSettingsForms() {
  const pending = computed(() => [...entries].filter(entry => entry.dirty()))
  const dirty = computed(() => pending.value.length > 0)
  const saving = computed(() => pending.value.some(entry => entry.saving()))
  const blocked = computed(() => pending.value.some(entry => entry.blocked?.()))
  const title = computed(() => {
    const [first] = pending.value
    if (pending.value.length === 1 && first?.items) return textOf(first.title)
    return 'Ungespeicherte Änderungen'
  })
  const items = computed(() => pending.value.flatMap(entry => entry.items?.() ?? [textOf(entry.title)]))

  /** One after the other, so that a requested confirmation (step-up) appears only once. */
  async function saveAll() {
    for (const entry of pending.value) {
      if ((await entry.save()) === false) return
      await nextTick()
      await settled(entry)
    }
  }

  function resetAll() {
    for (const entry of pending.value) entry.reset()
  }

  return { dirty, saving, blocked, title, items, saveAll, resetAll }
}

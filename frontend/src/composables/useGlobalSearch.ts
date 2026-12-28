import { computed, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { moduleOfPath, useSearchShortcuts } from '@/composables/useSearchShortcuts'
import { useClientConfiguration } from '@/composables/useClientConfiguration'
import { useSearchStore } from '@/stores/search'
import type { SearchEntry, SearchKind, SearchResult, SearchSection, SearchShortcut } from '@/types/search'
import { matchesAllWords } from '@/utils/searchText'

const TYPING_PAUSE_MS = 160
const MAX_SHORTCUTS = 4

const recordEntry = (result: SearchResult): SearchEntry => ({ key: `${result.kind}:${result.id}`, type: 'record', result })
const shortcutEntry = (shortcut: SearchShortcut): SearchEntry => ({ key: shortcut.to, type: 'shortcut', shortcut })

/** Query, area filter, rows and selection of the search window. */
export function useGlobalSearch() {
  const store = useSearchStore()
  const route = useRoute()
  const { actions, pages } = useSearchShortcuts()
  const { configuration } = useClientConfiguration()

  const query = ref('')
  const kind = ref('')
  const selectedKey = ref<string | null>(null)
  const module = computed(() => moduleOfPath(route.path))
  const text = computed(() => query.value.trim())
  /** Typed, but the answer on screen belongs to an earlier query. */
  const waiting = computed(() =>
    !!text.value && !store.error && (store.loading || store.answeredQuery !== text.value))

  /** Organisations may rename these modules. */
  const ownLabels = computed<Record<string, string>>(() => ({
    member: configuration.member_label,
    service: configuration.service_label,
    training_session: configuration.training_label,
  }))
  const kindLabel = (name: string, label: string) => ownLabels.value[name] || label
  const currentFirst = <T extends { module: string }>(list: T[]) =>
    [...list.filter(entry => entry.module === module.value), ...list.filter(entry => entry.module !== module.value)]
  const kinds = computed<SearchKind[]>(() =>
    currentFirst(store.kinds).map(entry => ({ ...entry, label: kindLabel(entry.kind, entry.label) })))

  function startSections(): SearchSection[] {
    return [
      { key: 'recent', label: 'Zuletzt geöffnet', hint: '', entries: store.recent.map(recordEntry) },
      { key: 'actions', label: 'Schnell starten', hint: '', entries: currentFirst(actions.value).map(shortcutEntry) },
    ]
  }

  function resultSections(): SearchSection[] {
    const groups = (store.response?.groups ?? []).map(group => ({
      key: group.kind,
      label: kindLabel(group.kind, group.label),
      hint: group.has_more ? 'Weitere vorhanden' : group.current_module ? 'Aktuelle Seite' : '',
      entries: group.results.map(recordEntry),
    }))
    const shortcuts = kind.value
      ? []
      : [...actions.value, ...pages.value]
        .filter(shortcut => matchesAllWords(`${shortcut.label} ${shortcut.description}`, text.value))
        .slice(0, MAX_SHORTCUTS)
    const others = store.response?.other_departments
    return [
      ...groups,
      { key: 'shortcuts', label: 'Seiten und Aktionen', hint: '', entries: shortcuts.map(shortcutEntry) },
      {
        key: 'other-departments',
        label: 'In anderen Abteilungen',
        hint: others?.has_more ? 'Weitere vorhanden' : 'Öffnen wechselt die Abteilung',
        entries: (others?.results ?? []).map(recordEntry),
      },
    ]
  }

  const sections = computed(() =>
    (text.value ? resultSections() : startSections()).filter(section => section.entries.length))
  const entries = computed(() => sections.value.flatMap(section => section.entries))
  const selected = computed(() => entries.value.find(entry => entry.key === selectedKey.value) ?? entries.value[0] ?? null)

  function move(step: number) {
    if (!entries.value.length) return
    const at = entries.value.findIndex(entry => entry.key === selected.value?.key)
    const next = Math.min(Math.max(at + step, 0), entries.value.length - 1)
    selectedKey.value = entries.value[next]!.key
  }

  let timer: ReturnType<typeof setTimeout> | undefined
  function searchSoon(delay: number) {
    clearTimeout(timer)
    selectedKey.value = null
    if (!text.value) {
      store.clearResults()
      return
    }
    timer = setTimeout(() => void store.search(text.value, module.value, kind.value), delay)
  }
  watch(text, () => searchSoon(TYPING_PAUSE_MS))
  watch(kind, () => searchSoon(0))

  function restart(startQuery = '') {
    clearTimeout(timer)
    query.value = startQuery
    kind.value = ''
    selectedKey.value = null
  }

  return { query, text, kind, kinds, sections, selected, selectedKey, waiting, move, restart }
}

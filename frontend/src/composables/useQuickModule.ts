import { computed } from 'vue'
import { useModuleNavigation } from '@/composables/useModuleNavigation'
import { useAuthStore } from '@/stores/auth'

/** Always in the bottom bar anyway. */
const FIXED_AREAS = ['start', 'inbox']

/** The button in the middle of the bottom bar: the module this account needs most. */
export function useQuickModule() {
  const auth = useAuthStore()
  const { areas } = useModuleNavigation()

  const choices = computed(() => areas.value.filter(area => !FIXED_AREAS.includes(area.id)))
  const items = computed(() => choices.value.flatMap(area => area.items))
  const find = (to: string) => items.value.find(item => item.to === to)

  /** Whoever looks after the material but not after members works there. */
  const isStorekeeper = computed(() => auth.hasPerm('inventory.change_item') && !auth.hasPerm('members.change_member'))

  const standard = computed(() => {
    const preferred = isStorekeeper.value ? ['/inventory', '/members'] : ['/members']
    for (const to of preferred) {
      const item = find(to)
      if (item) return item
    }
    const work = choices.value.find(area => area.id !== 'own') ?? choices.value[0]
    return work?.items[0] ?? null
  })

  /** Empty while the account follows the standard. A module it may no longer open counts as not chosen. */
  const chosen = computed(() => (auth.user?.quick_module && find(auth.user.quick_module)) || null)
  const quickItem = computed(() => chosen.value ?? standard.value)

  async function choose(to: string) {
    await auth.updateProfile({ quick_module: to })
  }

  return { choices, standard, chosen, quickItem, choose }
}

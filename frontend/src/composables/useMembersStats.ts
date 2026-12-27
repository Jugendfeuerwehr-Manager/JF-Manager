import { ref } from 'vue'
import { membersApi } from '@/api/members'
import type { MemberStats } from '@/types/members'
import { cachedLoader } from '@/utils/responseCache'

export function useMembersStats() {
  const statsExpanded = ref(false)
  const statsLoading = ref(false)
  const stats = ref<MemberStats | null>(null)

  const fetchStats = cachedLoader({
    name: 'memberStatistics',
    request: () => membersApi.getStatistics(),
    apply: (data) => { stats.value = data },
    loading: statsLoading,
  })

  async function loadStats() {
    if (stats.value) return
    await fetchStats().catch(() => { stats.value = null })
  }

  async function toggleStats() {
    statsExpanded.value = !statsExpanded.value
    if (statsExpanded.value && !stats.value) {
      await loadStats()
    }
  }

  return {
    statsExpanded,
    statsLoading,
    stats,
    loadStats,
    toggleStats,
  }
}

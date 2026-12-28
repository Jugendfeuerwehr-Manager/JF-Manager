import { ref } from 'vue'
import { membersApi } from '@/api/members'
import type { MemberStats } from '@/types/members'

export function useMembersStats() {
  const statsExpanded = ref(false)
  const statsLoading = ref(false)
  const stats = ref<MemberStats | null>(null)

  async function loadStats() {
    if (stats.value) return
    statsLoading.value = true
    try {
      const response = await membersApi.getStatistics()
      stats.value = response.data
    } catch {
      stats.value = null
    } finally {
      statsLoading.value = false
    }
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

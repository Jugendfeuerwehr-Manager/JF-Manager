import { useDutiesStore } from '@/stores/duties'
import { useInboxStore } from '@/stores/inbox'
import { openAnswersText } from '@/utils/duties'
import type { NavItem } from '@/composables/useModuleNavigation'

export interface NavCount {
  value: number
  /** Added to the hidden part of the link name, e.g. ", 1 offener Antrag". */
  text: string
}

const NOTHING: NavCount = { value: 0, text: '' }

/** What waits behind an entry of the navigation. */
export function useNavigationCounts() {
  const inbox = useInboxStore()
  const duties = useDutiesStore()

  function countOf(to: string): NavCount {
    if (to === '/eingang' && inbox.counts.total > 0) return { value: inbox.counts.total, text: `, ${inbox.counts.total} offen` }
    if (to === '/ich/dienste' && duties.openCount > 0) return { value: duties.openCount, text: `, ${openAnswersText(duties.openCount)}` }
    const requests = inbox.counts.by_category?.requests ?? 0
    if (to === '/portal-verwaltung' && requests > 0) return { value: requests, text: `, ${requests} ${requests === 1 ? 'offener Antrag' : 'offene Anträge'}` }
    return NOTHING
  }

  /** Sum for the entry of a closed area. */
  function countOfArea(items: NavItem[]): NavCount {
    const counts = items.map(item => countOf(item.to)).filter(count => count.value > 0)
    if (counts.length < 2) return counts[0] ?? NOTHING
    const value = counts.reduce((sum, count) => sum + count.value, 0)
    return { value, text: `, ${value} offen` }
  }

  return { countOf, countOfArea }
}

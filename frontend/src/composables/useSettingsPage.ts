import { computed } from 'vue'
import { useRoute } from 'vue-router'
import { useSettingsStore } from '@/stores/settings'

/** Where in the settings the open address belongs: page, topic and group. */
export function useSettingsPage() {
  const route = useRoute()
  const settings = useSettingsStore()

  const pageId = computed(() => {
    const [, area, page] = route.path.split('/')
    if (area !== 'settings') return ''
    // The layout editors belong to the e-mail templates.
    return page === 'email-layouts' ? 'email-templates' : page ?? ''
  })
  const group = computed(() => settings.navGroups.find(entry => entry.topics.some(topic => topic.pages.some(page => page.id === pageId.value))) ?? null)
  const topic = computed(() => group.value?.topics.find(entry => entry.pages.some(page => page.id === pageId.value)) ?? null)
  const page = computed(() => topic.value?.pages.find(entry => entry.id === pageId.value) ?? null)

  return { pageId, group, topic, page }
}

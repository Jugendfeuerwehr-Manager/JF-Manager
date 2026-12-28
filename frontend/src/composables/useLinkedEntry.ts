import { computed, nextTick, watch, type Ref } from 'vue'
import { useRoute } from 'vue-router'

/**
 * "?group=5" on a page without a page per entry: scrolls the element with
 * `data-entry="5"` into view once the list is there and returns its id.
 */
export function useLinkedEntry(parameter: string, ready: Ref<boolean>) {
  const route = useRoute()
  const linkedId = computed(() => {
    const id = Number(route.query[parameter])
    return Number.isInteger(id) && id > 0 ? id : null
  })

  watch([linkedId, ready], async () => {
    if (!linkedId.value || !ready.value) return
    await nextTick()
    document.querySelector(`[data-entry="${linkedId.value}"]`)
      ?.scrollIntoView({ block: 'nearest', inline: 'center' })
  }, { immediate: true })

  return linkedId
}

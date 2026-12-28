import { watch } from 'vue'
import { useRoute } from 'vue-router'

/** The id in "?asset=5", or null. */
export function linkedId(value: unknown): number | null {
  const id = Number(value)
  return Number.isInteger(id) && id > 0 ? id : null
}

/**
 * Opens the record named in the address when the address changes while the page is already
 * open, e.g. a hit of the global search. The first opening stays with the page.
 */
export function useLinkedRecord(parameter: string, current: () => number | null | undefined, open: (id: number) => void) {
  const route = useRoute()
  const page = route.name
  watch(() => (route.name === page ? linkedId(route.query[parameter]) : null), (id) => {
    if (id && id !== current()) open(id)
  })
}

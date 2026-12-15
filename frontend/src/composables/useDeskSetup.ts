import { onMounted, onUnmounted, ref } from 'vue'

/** A wide screen operated with mouse and keyboard, as opposed to a phone or tablet in the hand. */
export const DESK_QUERY = '(min-width: 1024px) and (hover: hover) and (pointer: fine)'

/**
 * Whether the screen is a PC workplace. Screens decide by themselves which way of
 * working fits (e.g. counting at the keyboard instead of the phone flow) instead
 * of asking the user to pick a mode.
 */
export function useDeskSetup() {
  const media = typeof window !== 'undefined' && window.matchMedia ? window.matchMedia(DESK_QUERY) : null
  const isDesk = ref(media?.matches ?? false)
  const update = (event: MediaQueryListEvent) => {
    isDesk.value = event.matches
  }
  onMounted(() => media?.addEventListener('change', update))
  onUnmounted(() => media?.removeEventListener('change', update))
  return { isDesk }
}

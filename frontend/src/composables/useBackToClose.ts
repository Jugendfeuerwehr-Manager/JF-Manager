import { onBeforeUnmount, watch, type Ref } from 'vue'
import { closeOnBack } from '@/router/backToClose'

/** Lets the phone's "back" close an overlay for as long as `active` is true. */
export function useBackToClose(active: Readonly<Ref<boolean>>, close: () => void) {
  let release: (() => void) | null = null

  function stop() {
    release?.()
    release = null
  }

  watch(active, (isActive) => {
    stop()
    if (isActive) release = closeOnBack(close)
  }, { immediate: true })
  onBeforeUnmount(stop)
}

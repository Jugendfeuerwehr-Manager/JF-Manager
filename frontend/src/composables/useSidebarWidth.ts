import { ref } from 'vue'

const STORAGE_KEY = 'jf-sidebar-narrow'

function readStored(): boolean {
  try {
    return localStorage.getItem(STORAGE_KEY) === '1'
  } catch {
    return false
  }
}

/** The desktop navigation as a narrow bar with icons; a choice for this device. */
const narrow = ref(readStored())

export function useSidebarWidth() {
  function setNarrow(value: boolean) {
    narrow.value = value
    try {
      localStorage.setItem(STORAGE_KEY, value ? '1' : '0')
    } catch {
      // Storage may be unavailable (private mode); the choice then lasts for this visit only.
    }
  }

  return { narrow, setNarrow }
}

<template>
  <div ref="root" class="when-visible" :class="{ 'when-visible--waiting': !seen }">
    <slot v-if="seen" />
  </div>
</template>

<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref } from 'vue'

/**
 * Builds its content, and with it the requests of that content, only once the place is
 * scrolled into view. Without the browser function the content is there right away.
 */
const emit = defineEmits<{ visible: [] }>()

/** Starts a little early, so scrolling down usually meets finished content. */
const MARGIN = '200px'

const root = ref<HTMLElement | null>(null)
const seen = ref(false)
let observer: IntersectionObserver | null = null

function show() {
  observer?.disconnect()
  observer = null
  seen.value = true
  emit('visible')
}

onMounted(() => {
  if (typeof IntersectionObserver === 'undefined' || !root.value) return show()
  observer = new IntersectionObserver((entries) => {
    if (entries.some((entry) => entry.isIntersecting)) show()
  }, { rootMargin: MARGIN })
  observer.observe(root.value)
})
onBeforeUnmount(() => observer?.disconnect())
</script>

<style scoped>
/* The content takes part in the layout around it as if this element were not there. */
.when-visible {
  display: contents;
}

/* Room for the content to come: blocks below must not count as visible, and the page keeps its height. */
.when-visible--waiting {
  display: block;
  min-height: 8rem;
}
</style>

<template>
  <span class="qualification" :class="`qualification--${state}`" :title="title">
    <i :class="icon" aria-hidden="true"></i>
    <span>{{ name || label }}<span v-if="name" class="sr-only">, {{ label }}</span></span>
  </span>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import type { QualificationState } from '@/types/memberTable'
import { formatIsoDate } from '@/utils/memberColumns'

/** With `name`: one of several; without: the cell of a single qualification. Icon and text carry the state. */
const props = defineProps<{ state: QualificationState; expires: string | null; name?: string; via?: string | null }>()

const icon = computed(
  () => ({ valid: 'pi pi-check-circle', expiring: 'pi pi-clock', expired: 'pi pi-exclamation-circle' })[props.state],
)
const label = computed(() => {
  if (props.state === 'expired') return 'abgelaufen'
  if (props.via) return `durch ${props.via}`
  return props.expires ? `bis ${formatIsoDate(props.expires)}` : 'vorhanden'
})
const title = computed(() => {
  const until = formatIsoDate(props.expires)
  const when = until ? `${props.state === 'expired' ? 'abgelaufen am' : 'gültig bis'} ${until}` : 'gültig ohne Ablauf'
  return [props.name, when, props.via ? `über ${props.via}` : ''].filter(Boolean).join(', ')
})
</script>

<style scoped>
.qualification {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 2px var(--jf-space-1);
  border-radius: 999px;
  font-size: var(--jf-text-xs);
  font-weight: var(--jf-weight-semibold);
  line-height: 1.5;
}

.qualification i {
  font-size: 0.75rem;
}

.qualification--valid { background: var(--jf-color-success-surface); color: var(--jf-color-success); }
.qualification--expiring { background: var(--jf-color-warning-surface); color: var(--jf-color-warning); }
.qualification--expired { background: var(--jf-color-danger-surface); color: var(--jf-color-danger); }

.sr-only { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); white-space: nowrap; }
</style>

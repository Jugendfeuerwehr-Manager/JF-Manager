<template>
  <tr>
    <th scope="row">{{ label }} <span v-if="hint" class="hint">{{ hint }}</span><slot /></th>
    <td v-for="gender in GENDERS" :key="gender">
      <input
        v-if="editable"
        type="number"
        min="0"
        class="adm-input number"
        :value="counts?.[gender] ?? ''"
        :aria-label="`${label} ${gender.toUpperCase()}`"
        @change="change(gender, ($event.target as HTMLInputElement).value)"
      />
      <CopyValue v-else :value="counts?.[gender]" />
    </td>
    <td><CopyValue :value="counts?.total" /></td>
    <td><CopyValue :row="GENDERS.map((gender) => counts?.[gender] ?? 0)" /></td>
  </tr>
</template>

<script setup lang="ts">
import CopyValue from '@/components/membership/atoms/CopyValue.vue'
import '@/components/admissions/atoms/admInput.css'
import type { GenderCounts } from '@/types/membership'

const GENDERS = ['m', 'w', 'd'] as const
const props = defineProps<{ label: string; hint?: string; counts?: GenderCounts | null; editable: boolean }>()
const emit = defineEmits<{ change: [counts: GenderCounts] }>()

function change(gender: (typeof GENDERS)[number], text: string) {
  const { m = 0, w = 0, d = 0 } = props.counts ?? {}
  const next = { m, w, d, [gender]: Math.max(0, Math.trunc(Number(text)) || 0) }
  emit('change', { ...next, total: next.m + next.w + next.d })
}
</script>

<style scoped>
.number { width: 5.5rem; }
.hint { font-weight: normal; }
</style>

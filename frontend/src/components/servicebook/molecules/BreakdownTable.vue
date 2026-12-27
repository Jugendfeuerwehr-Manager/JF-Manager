<template>
  <table class="breakdown">
    <thead>
      <tr>
        <th scope="col">{{ label }}</th>
        <th v-if="services" scope="col" class="num">Dienste</th>
        <th scope="col" class="num">Quote</th>
        <td class="breakdown__bar"></td>
      </tr>
    </thead>
    <tbody>
      <tr v-for="row in rows" :key="row.id ?? 'none'">
        <th scope="row">{{ row.name || fallback }}</th>
        <td v-if="services" class="num">{{ services.get(row.name)?.count ?? '–' }}</td>
        <td class="num strong">{{ formatRate(row.rate) }}</td>
        <td class="breakdown__bar"><RateBar :rate="row.rate" /></td>
      </tr>
    </tbody>
  </table>
</template>

<script setup lang="ts">
import RateBar from '@/components/servicebook/atoms/RateBar.vue'
import type { AttendanceBreakdown } from '@/types/servicebook'
import { formatRate } from '@/utils/reportPeriod'

defineProps<{
  label: string
  rows: AttendanceBreakdown[]
  /** Shown for entries without a place or department. */
  fallback: string
  /** Number of services per name; leaves the column out if missing. */
  services?: Map<string, { count: number }>
}>()
</script>

<style scoped>
.breakdown { width: 100%; border-collapse: collapse; font-size: var(--jf-text-sm); }
th, td { padding: var(--jf-space-1) var(--jf-space-1) var(--jf-space-1) 0; border-bottom: 1px solid var(--jf-color-border); text-align: left; }
thead th { font-size: var(--jf-text-xs); font-weight: var(--jf-weight-semibold); color: var(--jf-color-text-muted); }
tbody th { font-weight: var(--jf-weight-medium); overflow-wrap: anywhere; }
.num { text-align: right; font-variant-numeric: tabular-nums; white-space: nowrap; }
.strong { font-weight: var(--jf-weight-semibold); }
.breakdown__bar { width: 30%; padding-right: 0; }
</style>

<template>
  <div class="report-fields">
    <div class="report-fields__category">
      <label for="report-category">Zählt in der Statistik als</label>
      <ReportCategorySelect id="report-category" v-model="category" aria-describedby="report-category-hint" />
      <p id="report-category-hint" class="report-fields__hint">{{ hint }}</p>
    </div>
    <!-- Rarely needed, so it stays folded and out of the way of everyday work. -->
    <details :open="topicsOpen">
      <summary>Das war auch …<template v-if="topics.length"> ({{ topics.length }})</template></summary>
      <p class="report-fields__hint">Ein Haken beantwortet die Frage in der Jahresmeldung mit Ja.</p>
      <div class="report-fields__topics" role="group" aria-label="Das war auch …">
        <label v-for="(label, value) in REPORT_TOPIC_LABELS" :key="value">
          <input v-model="topics" type="checkbox" :value="value" />
          {{ label }}
        </label>
      </div>
    </details>
  </div>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import ReportCategorySelect from '@/components/servicebook/atoms/ReportCategorySelect.vue'
import { REPORT_TOPIC_LABELS, type ReportCategory, type ReportTopic } from '@/types/servicebook'

const category = defineModel<ReportCategory | ''>('category', { required: true })
const topics = defineModel<ReportTopic[]>('topics', { required: true })

/** Only decided once, so ticking a box does not fold the list. */
const topicsOpen = ref(topics.value.length > 0)

const hint = computed(() => {
  if (!category.value) return 'Kannst du offen lassen und später für alle Dienste auf einmal nachholen.'
  if (category.value === 'not_counted') return 'Zum Beispiel eine Besprechung der Betreuenden oder ein reiner Helferdienst.'
  if (category.value === 'day_event') return 'Zum Beispiel Zeltlager, Ausflug oder Berufsfeuerwehrtag. Gezählt werden die Tage.'
  return 'Zählt als ein Gruppenabend mit seiner Dauer.'
})
</script>

<style scoped>
.report-fields { display: flex; flex-direction: column; gap: var(--jf-space-2); }
.report-fields__category { display: flex; flex-direction: column; gap: 6px; max-width: 28rem; }
.report-fields__category label, summary { font-size: var(--jf-text-sm); font-weight: var(--jf-weight-semibold); }
.report-fields__hint { margin: 0; font-size: var(--jf-text-sm); font-weight: 400; color: var(--jf-color-text-muted); }
summary { display: flex; align-items: center; gap: var(--jf-space-1); min-height: var(--jf-touch-target, 44px); cursor: pointer; }
summary::before { content: '▸'; }
details[open] > summary::before { content: '▾'; }
summary::-webkit-details-marker { display: none; }
.report-fields__topics { display: grid; grid-template-columns: repeat(auto-fill, minmax(min(100%, 17rem), 1fr)); column-gap: var(--jf-space-2); }
.report-fields__topics label { display: flex; align-items: center; gap: var(--jf-space-1); min-height: var(--jf-touch-target, 44px); cursor: pointer; }
.report-fields__topics input { flex: none; width: 1.25rem; height: 1.25rem; accent-color: var(--jf-color-primary); }
</style>

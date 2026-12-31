<template>
  <section class="movement-preview" aria-labelledby="movement-preview-title" aria-live="polite">
    <h3 id="movement-preview-title" class="movement-preview__title">
      <i class="pi pi-chart-bar" aria-hidden="true"></i>
      Beim Speichern im Mitgliedschaftsverlauf erfasst
    </h3>
    <ul class="movement-preview__list">
      <li v-for="(movement, index) in movements" :key="index" class="movement-preview__item" :data-tone="movement.tone">
        <span class="movement-preview__dot" aria-hidden="true"></span>
        <div>
          <p class="movement-preview__text">{{ movement.text }}</p>
          <p v-if="annualReport" class="movement-preview__report">
            {{ movement.report ?? 'Zählt in der Jahresmeldung nicht als Zu- oder Abgang' }}
          </p>
          <p v-if="annualReport && movement.warning" class="movement-preview__warning">
            <i class="pi pi-exclamation-triangle" aria-hidden="true"></i>{{ movement.warning }}
          </p>
        </div>
      </li>
    </ul>
  </section>
</template>

<script setup lang="ts">
import { useAnnualReportModule } from '@/composables/useAnnualReportModule'
import type { PlannedMovement } from '@/utils/membershipMovements'

interface Props {
  movements: PlannedMovement[]
}

defineProps<Props>()
const { enabled: annualReport } = useAnnualReportModule()
</script>

<style scoped>
.movement-preview {
  margin-top: var(--jf-space-2);
  padding: var(--jf-space-1-5) var(--jf-space-2);
  border: 1px solid var(--jf-color-border);
  border-radius: var(--jf-radius-md);
  background: var(--jf-color-ground);
}

.movement-preview__title {
  display: flex;
  align-items: center;
  gap: var(--jf-space-1);
  margin: 0 0 var(--jf-space-1);
  font-size: 0.9375rem;
  font-weight: var(--jf-weight-semibold);
}

.movement-preview__list {
  display: flex;
  flex-direction: column;
  gap: var(--jf-space-1);
  margin: 0;
  padding: 0;
  list-style: none;
}

.movement-preview__item {
  display: flex;
  gap: var(--jf-space-1);
}

.movement-preview__dot {
  flex: none;
  width: 10px;
  height: 10px;
  margin-top: 0.4rem;
  border-radius: 50%;
  background: var(--jf-color-text-muted);
}

.movement-preview__item[data-tone='join'] .movement-preview__dot {
  background: var(--jf-color-success);
}

.movement-preview__item[data-tone='exit'] .movement-preview__dot {
  background: var(--jf-color-danger);
}

.movement-preview__item[data-tone='undo'] .movement-preview__dot {
  border: 2px solid var(--jf-color-text-muted);
  background: transparent;
}

.movement-preview__text,
.movement-preview__report,
.movement-preview__warning {
  margin: 0;
}

.movement-preview__report {
  font-size: 0.875rem;
  color: var(--jf-color-text-muted);
}

.movement-preview__warning {
  display: flex;
  align-items: center;
  gap: var(--jf-space-0-5);
  font-size: 0.875rem;
  color: var(--jf-color-danger);
}
</style>

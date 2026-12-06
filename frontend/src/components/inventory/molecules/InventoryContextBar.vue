<template>
  <section class="context-bar" :style="accentStyle" aria-label="Welches Inventar gezeigt wird">
    <span class="context-bar__dot" aria-hidden="true"></span>
    <div class="context-bar__text">
      <strong>{{ title }}</strong>
      <span>{{ scope }}</span>
      <span v-if="responsibility" class="context-bar__responsibility">{{ responsibility }}</span>
    </div>
  </section>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { useDepartmentsStore } from '@/stores/departments'
import { useInventoryStore } from '@/stores/inventory'

/**
 * Names the inventory shown under the department switcher and who is
 * responsible for what in it. The switcher narrows the view; rights always
 * follow the department that owns an article or a storage location.
 */
const departments = useDepartmentsStore()
const inventory = useInventoryStore()

const department = computed(() => departments.activeDepartment)

const title = computed(() => {
  if (!department.value) return 'Inventar aller Abteilungen'
  const code = department.value.code ? ` (${department.value.code})` : ''
  return `Inventar ${department.value.name}${code}`
})

const counts = computed(() => {
  const places = inventory.storageLocations
  const id = department.value?.id ?? null
  return {
    own: id === null ? 0 : places.filter((l) => l.department === id).length,
    central: places.filter((l) => l.department === null).length,
    shared: id === null ? 0 : places.filter((l) => l.department !== id && l.department !== null).length,
  }
})

const scope = computed(() => {
  if (!department.value) {
    return 'Material und Lagerorte aller Abteilungen, für die du freigeschaltet bist. Wähle oben eine Abteilung, um nur ihr Inventar zu sehen.'
  }
  const parts = [`${counts.value.own} eigene`]
  if (counts.value.central) parts.push(`${counts.value.central} zentrale`)
  if (counts.value.shared) parts.push(`${counts.value.shared} freigegebene`)
  return `Material der Abteilung und zentrales Material · Lagerorte: ${parts.join(', ')}`
})

const responsibility = computed(() => {
  if (!department.value) return 'Zuständig ist jeweils die Abteilung, der ein Artikel oder Lagerort gehört.'
  const central = counts.value.central ? ' Zentrale Lagerorte verwaltet die Organisation.' : ''
  const shared = counts.value.shared ? ' Freigegebene Lagerorte verwaltet ihre Besitzerabteilung; ihr lagert dort nur euer Material.' : ''
  return `Eigene Lagerorte und Artikel verwaltet ${department.value.name}.${central}${shared}`
})

const accentStyle = computed(() => ({ '--context-accent': department.value?.color || 'var(--jf-color-primary)' }))
</script>

<style scoped>
.context-bar {
  display: flex;
  align-items: flex-start;
  gap: var(--jf-space-1-5);
  padding: var(--jf-space-1-5) var(--jf-space-2);
  margin-bottom: var(--jf-space-2);
  background: var(--jf-color-card);
  border: 1px solid var(--jf-color-border);
  border-left: 4px solid var(--context-accent);
  border-radius: var(--jf-radius-md);
}

.context-bar__dot {
  width: 0.65rem;
  height: 0.65rem;
  margin-top: 0.4rem;
  flex-shrink: 0;
  border-radius: 999px;
  background: var(--context-accent);
}

.context-bar__text {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
  font-size: var(--jf-text-sm);
  color: var(--jf-color-text-muted);
}

.context-bar__text strong {
  font-size: var(--jf-text-md);
  color: var(--jf-color-text);
}
</style>

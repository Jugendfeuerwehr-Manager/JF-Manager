<template>
  <section v-if="visible" class="location-hint" role="note">
    <strong>Bestand hängt immer an einem Lagerort</strong>
    <p v-if="single">
      Alles, was du hier zählst, gehört zum Lagerort <strong>{{ locationName }}</strong>. Es gibt keinen anderen
      Lagerort; ein Teil, das gerade woanders liegt, zählst du einfach hier mit.
    </p>
    <p v-else>
      Jede Zahl, die du hier eingibst, gilt für den Ort, der oben markiert ist. Wechselst du den Raum oder das Regal,
      tippe zuerst den neuen Ort an.
    </p>
    <p>Ausgegebene Kleidung bei Mitgliedern wird hier nicht gezählt.</p>
    <button type="button" class="location-hint__ok" @click="emit('dismiss')">Verstanden</button>
  </section>
</template>

<script setup lang="ts">
interface Props {
  visible: boolean
  single: boolean
  locationName?: string
}
withDefaults(defineProps<Props>(), { locationName: '' })
const emit = defineEmits<{ dismiss: [] }>()
</script>

<style scoped>
.location-hint {
  background: var(--jf-color-info-surface);
  color: var(--jf-color-info);
  border: 1px solid var(--p-blue-200);
  border-radius: var(--jf-radius-lg);
  padding: var(--jf-space-1-5) var(--jf-space-1-5) var(--jf-space-1);
  display: flex;
  flex-direction: column;
  gap: var(--jf-space-0-5);
  font-size: var(--jf-text-sm);
  line-height: var(--jf-leading-normal);
}
.location-hint p { margin: 0; }
.location-hint__ok {
  align-self: flex-end;
  font: inherit;
  font-weight: var(--jf-weight-semibold);
  color: inherit;
  background: none;
  border: 0;
  min-height: 2.25rem;
  padding: 0 var(--jf-space-1);
  cursor: pointer;
}
.location-hint__ok:focus-visible { outline: var(--jf-focus-ring); }
</style>

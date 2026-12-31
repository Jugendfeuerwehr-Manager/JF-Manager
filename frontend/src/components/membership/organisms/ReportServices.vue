<template>
  <section class="adm-card" aria-label="Dienste zuordnen">
    <p class="adm-page__lead">
      Sage bei jedem Dienst einmal, als was er zählt. Daraus entstehen Anzahl, Dauer und die Ja-Antworten. Dasselbe geht
      direkt beim Anlegen eines Dienstes.
    </p>
    <label class="filter"><input v-model="onlyOpen" type="checkbox" class="adm-check" /> Nur offene zeigen</label>
    <p v-if="loading && !services.length" class="adm-page__lead">Lade Dienste …</p>
    <p v-else-if="!shown.length" class="adm-page__lead">
      {{ services.length ? 'Alle Dienste sind zugeordnet.' : 'Für dieses Jahr stehen keine Dienste im Dienstbuch.' }}
    </p>
    <ul v-else class="services">
      <li v-for="service in shown" :key="service.id">
        <div class="services__text">
          <RouterLink :to="{ name: 'service-edit', params: { id: service.id } }">{{ service.topic || 'Dienst ohne Thema' }}</RouterLink>
          <span class="services__meta">
            {{ formatDate(service.start) }}<template v-if="service.department == null"> · alle Abteilungen</template>
            <template v-if="service.report_topics?.length"> · auch: {{ service.report_topics.map((topic) => REPORT_TOPIC_LABELS[topic]).join('; ') }}</template>
          </span>
        </div>
        <ReportCategorySelect
          class="services__select"
          :model-value="service.report_category ?? ''"
          :disabled="saving || !editable(service)"
          :aria-label="`${service.topic || 'Dienst'} am ${formatDate(service.start)} zählt als`"
          @update:model-value="assign(service, $event)"
        />
        <p v-if="offer?.id === service.id" class="services__offer" role="status">
          <AdmButton icon="pi pi-clone" :disabled="saving" @click="assignSame">
            Auch für {{ offer.ids.length }} {{ offer.ids.length === 1 ? 'weiteren offenen Dienst' : 'weitere offene Dienste' }} „{{ service.topic }}“
          </AdmButton>
        </p>
      </li>
    </ul>
  </section>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import AdmButton from '@/components/admissions/atoms/AdmButton.vue'
import ReportCategorySelect from '@/components/servicebook/atoms/ReportCategorySelect.vue'
import '@/components/admissions/atoms/admInput.css'
import '@/components/admissions/atoms/admPage.css'
import { REPORT_TOPIC_LABELS, type ReportCategory, type Service } from '@/types/servicebook'

const props = defineProps<{
  services: Service[]
  loading: boolean
  saving: boolean
  editable: (service: Service) => boolean
}>()
const emit = defineEmits<{ assign: [ids: number[], category: ReportCategory | ''] }>()

const onlyOpen = ref(true)
/** Rows stay where they are after a choice; only the filter or another year renews the list. */
const openIds = ref(new Set<number>())
const renew = () => { openIds.value = new Set(props.services.filter((service) => !service.report_category).map(({ id }) => id)) }
watch([onlyOpen, () => props.services.map(({ id }) => id).join()], renew, { immediate: true })
const shown = computed(() => (onlyOpen.value ? props.services.filter(({ id }) => openIds.value.has(id)) : props.services))

/** The same evening usually comes up many times a year. */
const offer = ref<{ id: number; ids: number[]; category: ReportCategory } | null>(null)

const formatDate = (iso: string) =>
  new Date(iso).toLocaleDateString('de-DE', { weekday: 'short', day: '2-digit', month: '2-digit', year: 'numeric' })

function assign(service: Service, category: ReportCategory | '') {
  const same = service.topic && category
    ? props.services.filter((other) =>
        other.id !== service.id && other.topic === service.topic && !other.report_category && props.editable(other))
    : []
  offer.value = same.length && category ? { id: service.id, ids: same.map(({ id }) => id), category } : null
  emit('assign', [service.id], category)
}

function assignSame() {
  if (!offer.value) return
  emit('assign', offer.value.ids, offer.value.category)
  offer.value = null
}
</script>

<style scoped>
.filter { display: inline-flex; align-items: center; gap: var(--jf-space-1); min-height: var(--jf-touch-target, 44px); }
.services { margin: 0; padding: 0; list-style: none; }
.services li { display: flex; flex-wrap: wrap; align-items: center; gap: var(--jf-space-1) var(--jf-space-2); padding: var(--jf-space-1) 0; border-top: 1px solid var(--jf-color-border); }
.services__text { display: flex; flex: 1 1 16rem; flex-direction: column; min-width: 0; overflow-wrap: anywhere; }
.services__text a { display: inline-flex; align-items: center; min-height: var(--jf-touch-target, 44px); color: inherit; }
.services__meta { font-size: var(--jf-text-sm); color: var(--jf-color-text-muted); }
.services__select { flex: 0 1 20rem; }
.services__offer { flex-basis: 100%; margin: 0; }
@media (max-width: 640px) { .services__select { flex-basis: 100%; } }
</style>

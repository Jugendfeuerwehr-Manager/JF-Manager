<template>
  <AppDialog :visible="open" :header="`Version ${nextVersion} veröffentlichen`" :style="{ width: '34rem' }" @update:visible="emit('close')">
    <form id="publish-form" class="adm-form" @submit.prevent="emit('publish', note)">
      <p class="publish__lead">
        Neue Anträge nutzen ab sofort diese Fassung. Eingereichte Anträge behalten ihre Version und ihr Siegel.
      </p>

      <ul class="publish__checks">
        <li v-for="check in checks" :key="check.title" class="publish__check" :class="{ 'publish__check--open': !check.ok }">
          <span class="publish__mark" aria-hidden="true">{{ check.ok ? '✓' : '!' }}</span>
          <div>
            <strong>{{ check.title }}</strong>
            <p v-if="check.detail">{{ check.detail }}</p>
            <RouterLink v-if="check.link" :to="check.link.to" class="publish__link" @click="emit('close')">{{ check.link.label }} →</RouterLink>
          </div>
        </li>
      </ul>

      <AdmField input-id="change-note" label="Änderungshinweis (optional)">
        <input id="change-note" v-model="note" class="adm-input" maxlength="300" />
      </AdmField>
      <p v-if="error" class="publish__error" role="alert">{{ error }}</p>

    </form>
    <template #footer>
      <AdmButton variant="ghost" @click="emit('close')">Abbrechen</AdmButton>
      <AdmButton variant="primary" type="submit" form="publish-form" icon="pi pi-send" :loading="saving" :disabled="openCount > 0">
        {{ openCount ? `Erst ${openCount} ${openCount === 1 ? 'Punkt' : 'Punkte'} klären` : 'Veröffentlichen' }}
      </AdmButton>
    </template>
  </AppDialog>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { RouterLink, type RouteLocationRaw } from 'vue-router'
import AppDialog from '@/components/common/AppDialog.vue'
import AdmButton from '../atoms/AdmButton.vue'
import AdmField from '../atoms/AdmField.vue'
import '../atoms/admInput.css'

export interface PublishCheck {
  ok: boolean
  title: string
  detail?: string
  link?: { to: RouteLocationRaw; label: string }
}

interface Props {
  open: boolean
  nextVersion: number
  checks: PublishCheck[]
  saving?: boolean
  error?: string | null
}

const props = withDefaults(defineProps<Props>(), { saving: false, error: null })
const emit = defineEmits<{
  (e: 'close'): void
  (e: 'publish', note: string): void
}>()

const note = ref('')
const openCount = computed(() => props.checks.filter((check) => !check.ok).length)

watch(
  () => props.open,
  (open) => {
    if (open) note.value = ''
  }
)
</script>

<style scoped>
.publish__lead {
  margin: 0;
  font-size: var(--jf-text-sm);
  color: var(--jf-color-text-muted);
}

.publish__checks {
  display: flex;
  flex-direction: column;
  gap: var(--jf-space-1);
  max-height: 22rem;
  margin: 0;
  padding: 0;
  overflow-y: auto;
  list-style: none;
}

.publish__check {
  display: flex;
  gap: var(--jf-space-1-5);
  padding: var(--jf-space-1-5);
  border: 1px solid var(--jf-color-border);
  border-radius: var(--jf-radius-md);
}

.publish__check p {
  margin: var(--jf-space-0-5) 0 0;
  font-size: var(--jf-text-sm);
  color: var(--jf-color-text-muted);
}

.publish__check--open {
  border-color: var(--jf-color-warning);
  background: var(--jf-color-warning-surface);
}

.publish__check--open p {
  color: var(--jf-color-warning);
}

.publish__mark {
  flex: none;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 1.5rem;
  height: 1.5rem;
  border-radius: 50%;
  background: var(--jf-color-success-surface);
  color: var(--jf-color-success);
  font-weight: var(--jf-weight-semibold);
}

.publish__check--open .publish__mark {
  background: var(--jf-color-card);
  color: var(--jf-color-warning);
}

.publish__link {
  display: inline-block;
  margin-top: var(--jf-space-0-5);
  font-weight: var(--jf-weight-semibold);
  color: var(--jf-color-primary);
}

.publish__error {
  margin: 0;
  color: var(--jf-color-danger);
}
</style>

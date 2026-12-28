<script setup lang="ts">
/**
 * The one yes/no question of the app, a small window on a computer and a sheet at the bottom edge
 * on a phone. Rendered in App.vue; ask with `askConfirmation` (utils/confirmation.ts).
 */
import { computed, ref } from 'vue'
import ConfirmDialog from 'primevue/confirmdialog'
import { useBackToClose } from '@/composables/useBackToClose'
import { useMobile } from '@/composables/useMobile'

defineProps<{ group?: string }>()

const PARTS = { root: { class: 'app-confirm' }, mask: { class: 'app-confirm-mask' } }

/** Not part of PrimeVue's public types: whether the question is open, and closing it like the X does. */
interface QuestionState { visible: boolean, onHide: () => void }

const question = ref<QuestionState | null>(null)
const { isMobile } = useMobile()

useBackToClose(computed(() => isMobile.value && !!question.value?.visible), () => question.value?.onHide())
</script>

<template>
  <ConfirmDialog ref="question" :group="group" :draggable="false" :pt="PARTS" />
</template>

<style>
/* Not scoped: PrimeVue renders the question at the end of <body>. */
.app-confirm { width: min(520px, calc(100vw - 24px)); }
.app-confirm .p-confirmdialog-message { white-space: pre-line; }

/* The way out always looks the same, however a caller configured it, and never competes with the action. */
.app-confirm .p-confirmdialog-reject-button.p-button,
.app-confirm .p-confirmdialog-reject-button.p-button:not(:disabled):hover {
  border-color: var(--jf-color-border);
  background: var(--jf-color-card);
  color: var(--jf-color-text);
}

@media (max-width: 767.98px) {
  /* PrimeVue centres inline. */
  .app-confirm-mask { align-items: flex-end !important; }

  .app-confirm {
    width: 100vw;
    max-height: 92dvh;
    margin: 0;
    border: 0;
    border-radius: 20px 20px 0 0;
  }

  .app-confirm .p-dialog-header { padding: var(--jf-space-2) var(--jf-space-1) var(--jf-space-1) var(--jf-space-2); }
  .app-confirm .p-dialog-title { font-size: var(--jf-text-lg); }
  .app-confirm .p-dialog-close-button { width: 44px; height: 44px; }
  .app-confirm .p-dialog-content { padding: 0 var(--jf-space-2) var(--jf-space-2); }

  .app-confirm .p-dialog-footer {
    flex-direction: column-reverse;
    align-items: stretch;
    gap: var(--jf-space-1);
    padding: 0 var(--jf-space-2) calc(var(--jf-space-2) + env(safe-area-inset-bottom));
  }

  .app-confirm .p-dialog-footer .p-button { width: 100%; min-height: 48px; }
}
</style>

<script setup lang="ts">
/**
 * The one window of the app. All props, events and slots of PrimeVue's Dialog work here as well.
 *
 * Computer: a normal window. Phone: `form` fills the screen like a page of its own, `short`
 * (one or two inputs, a small choice) comes up from the bottom edge.
 * Yes/no questions belong in `askConfirmation`, not in here.
 */
import { computed } from 'vue'
import Dialog from 'primevue/dialog'
import { useBackToClose } from '@/composables/useBackToClose'
import { useMobile } from '@/composables/useMobile'

interface Props {
  kind?: 'form' | 'short'
  closable?: boolean
}

const props = withDefaults(defineProps<Props>(), { kind: 'form', closable: true })
const visible = defineModel<boolean>('visible', { default: false })

const { isMobile } = useMobile()
const isPage = computed(() => isMobile.value && props.kind === 'form')
const isSheet = computed(() => isMobile.value && props.kind === 'short')

useBackToClose(computed(() => isMobile.value && visible.value), () => {
  if (props.closable) visible.value = false
})
</script>

<template>
  <Dialog
    v-model:visible="visible"
    modal
    :closable="closable"
    :close-on-escape="closable"
    :draggable="!isMobile"
    :position="isSheet ? 'bottom' : 'center'"
    :class="['app-dialog', { 'app-dialog--page': isPage, 'app-dialog--sheet': isSheet }]"
  >
    <template v-if="isPage" #closeicon>
      <span class="pi pi-arrow-left" aria-hidden="true" />
    </template>
    <template v-for="(_, name) in $slots" :key="name" #[name]="slotProps">
      <slot :name="name" v-bind="slotProps ?? {}" />
    </template>
  </Dialog>
</template>

<style>
/* Not scoped: PrimeVue renders the window at the end of <body>. !important beats the width that callers set inline for the computer. */
.app-dialog { max-width: calc(100vw - 24px); }

.app-dialog.app-dialog--page {
  width: 100vw !important;
  max-width: none !important;
  height: 100dvh;
  max-height: none !important;
  margin: 0;
  border: 0;
  border-radius: 0;
}

.app-dialog--page .p-dialog-header {
  flex-direction: row-reverse;
  justify-content: flex-end;
  gap: var(--jf-space-1);
  padding: calc(var(--jf-space-1) + env(safe-area-inset-top)) var(--jf-space-2) var(--jf-space-1) var(--jf-space-1);
  border-bottom: 1px solid var(--jf-color-border);
}

.app-dialog--page .p-dialog-content {
  flex: 1;
  padding: var(--jf-space-2) var(--jf-space-2) calc(var(--jf-space-2) + env(safe-area-inset-bottom));
}

.app-dialog.app-dialog--sheet {
  width: 100vw !important;
  max-width: none !important;
  max-height: 92dvh;
  margin: 0 !important;
  border: 0;
  border-radius: 20px 20px 0 0;
}

.app-dialog--sheet .p-dialog-header { padding: var(--jf-space-2) var(--jf-space-1) var(--jf-space-1) var(--jf-space-2); }
.app-dialog--sheet .p-dialog-content { padding: 0 var(--jf-space-2) calc(var(--jf-space-2) + env(safe-area-inset-bottom)); }

:is(.app-dialog--page, .app-dialog--sheet) .p-dialog-title { font-size: var(--jf-text-lg); }
:is(.app-dialog--page, .app-dialog--sheet) .p-dialog-close-button { width: 44px; height: 44px; }

/* The footer already keeps its distance from the bottom edge. */
:is(.app-dialog--page, .app-dialog--sheet) .p-dialog-content:has(+ .p-dialog-footer) { padding-bottom: var(--jf-space-2); }

:is(.app-dialog--page, .app-dialog--sheet) .p-dialog-footer {
  padding: var(--jf-space-1-5) var(--jf-space-2) calc(var(--jf-space-1-5) + env(safe-area-inset-bottom));
  border-top: 1px solid var(--jf-color-border);
}

/* Buttons share the row and wrap when their labels do not fit; notes and wrappers get a row of their own. */
:is(.app-dialog--page, .app-dialog--sheet) .p-dialog-footer { flex-wrap: wrap; }
:is(.app-dialog--page, .app-dialog--sheet) .p-dialog-footer > :is(button, a) { flex: 1 1 auto; min-height: 48px; }
:is(.app-dialog--page, .app-dialog--sheet) .p-dialog-footer > :not(button, a) { flex: 1 0 100%; }

/* Small buttons are small for a mouse, not for a thumb. */
:is(.app-dialog--page, .app-dialog--sheet) .p-dialog-content .p-button { min-width: 44px; min-height: 44px; }

/* The window already fills the screen. */
.app-dialog--page .p-dialog-maximize-button { display: none; }
</style>

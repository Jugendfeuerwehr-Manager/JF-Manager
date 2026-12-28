/** The bus behind PrimeVue's `useConfirm`, which only works inside components. PrimeVue ships it without types. */
declare module 'primevue/confirmationeventbus' {
  import type { ConfirmationOptions } from 'primevue/confirmationoptions'

  const ConfirmationEventBus: {
    on(event: 'confirm', handler: (options: ConfirmationOptions) => void): void
    off(event: 'confirm', handler: (options: ConfirmationOptions) => void): void
    emit(event: 'confirm', options: ConfirmationOptions): void
  }
  export default ConfirmationEventBus
}

import ConfirmationEventBus from 'primevue/confirmationeventbus'

export interface ConfirmationQuestion {
  /** The question itself, e.g. "Vorlage löschen?". */
  header: string
  /** What happens, and what stays as it is. */
  message: string
  /** Names the action, e.g. "Löschen", never just "OK". */
  acceptLabel: string
  rejectLabel?: string
  /** Deleting, discarding or sealing: red button, and Enter does not trigger it. */
  danger?: boolean
}

let settlePrevious: (() => void) | null = null

/**
 * Asks a yes/no question in the one AppConfirmDialog of App.vue and resolves to the answer.
 * Closing the question counts as "no". Works outside of components, too, e.g. in route guards.
 */
export function askConfirmation(question: ConfirmationQuestion): Promise<boolean> {
  // A new question replaces the open one, which then counts as declined.
  settlePrevious?.()
  return new Promise((resolve) => {
    const settle = (answer: boolean) => {
      if (settlePrevious === decline) settlePrevious = null
      resolve(answer)
    }
    const decline = () => settle(false)
    settlePrevious = decline
    ConfirmationEventBus.emit('confirm', {
      header: question.header,
      message: question.message,
      acceptLabel: question.acceptLabel,
      rejectLabel: question.rejectLabel ?? 'Abbrechen',
      rejectProps: { severity: 'secondary', outlined: true },
      acceptProps: question.danger ? { severity: 'danger' } : undefined,
      defaultFocus: question.danger ? 'reject' : 'accept',
      accept: () => settle(true),
      reject: decline,
      onHide: decline,
    })
  })
}

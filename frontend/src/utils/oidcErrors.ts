// The backend only sends these fixed codes; never personal data or exception texts.
const ERROR_MESSAGES: Record<string, string> = {
  provider_error: 'Der Identity Provider hat die Anmeldung abgebrochen.',
  invalid_response: 'Ungültige Antwort des Identity Providers.',
  expired: 'Die Anmeldung ist abgelaufen oder wurde in einem anderen Browser gestartet. Bitte erneut anmelden.',
  disabled: 'SSO ist deaktiviert.',
  unavailable: 'Der Identity Provider ist derzeit nicht erreichbar.',
  verification_failed: 'Die Anmeldung konnte nicht bestätigt werden.',
  assurance_insufficient: 'Der Anmeldedienst hat den nötigen zweiten Faktor nicht bestätigt. Bitte richte ihn dort ein oder wende dich an die Administration.',
  account_mismatch: 'Beim Anmeldedienst ist ein anderes Konto angemeldet. Die Aktion wurde nicht bestätigt.',
  account_rejected: 'Für dieses Konto ist keine Anmeldung möglich. Bitte wende dich an die Administration.',
}

export function oidcErrorMessage(code: string): string {
  return ERROR_MESSAGES[code] ?? 'Die SSO-Anmeldung ist fehlgeschlagen.'
}

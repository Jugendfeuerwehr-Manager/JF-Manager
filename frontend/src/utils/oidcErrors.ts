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

// The same codes read differently for the person who is setting up the provider.
const TRIAL_MESSAGES: Record<string, string> = {
  client_rejected: 'Der Anmeldedienst hat JF-Manager abgewiesen. Meist ist das Client Secret falsch oder gehört zu einer anderen Client ID.',
  unavailable: 'JF-Manager erreicht den Anmeldedienst nicht. Prüfe die Issuer URL und ob der Server den Dienst über HTTPS erreicht.',
  verification_failed: 'Das ID-Token ließ sich nicht prüfen. Prüfe Client ID und Issuer URL; die Uhren beider Server müssen stimmen.',
  provider_error: 'Der Anmeldedienst hat die Anmeldung abgebrochen.',
  invalid_response: 'Der Anmeldedienst hat nicht wie erwartet geantwortet. Prüfe, ob „Authorization Code“ erlaubt ist.',
  expired: 'Die Probeanmeldung hat zu lange gedauert. Bitte starte sie erneut.',
}

export function trialErrorMessage(code: string): string {
  return TRIAL_MESSAGES[code] ?? 'Die Probeanmeldung ist fehlgeschlagen.'
}

export function oidcErrorMessage(code: string): string {
  return ERROR_MESSAGES[code] ?? 'Die SSO-Anmeldung ist fehlgeschlagen.'
}

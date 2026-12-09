import apiClient from '@/api'

/**
 * Datei aus der API (mit Anmeldung) in einem neuen Tab öffnen. Der Tab wird sofort geöffnet (sonst blockiert der
 * Browser das Pop-up nach dem Laden) und erhält die Datei, sobald sie da ist.
 */
export async function openApiFile(path: string, mime = 'application/pdf'): Promise<void> {
  const tab = window.open('', '_blank')
  const { data } = await apiClient.get<Blob>(path, { responseType: 'blob' })
  const url = URL.createObjectURL(new Blob([data], { type: data.type || mime }))
  if (tab) tab.location.href = url
  else window.location.href = url
  setTimeout(() => URL.revokeObjectURL(url), 60_000)
}

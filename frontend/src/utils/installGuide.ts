import type { InstallDevice } from '@/types/common'

export type InstallBrowser = 'safari' | 'firefox' | 'other'

export interface InstallTarget {
  device: InstallDevice
  browser: InstallBrowser
}

type BrowserInfo = Pick<Navigator, 'userAgent' | 'maxTouchPoints'>

/** Device and browser from the user agent; only used to choose the matching instructions. */
export function detectInstallTarget({ userAgent, maxTouchPoints }: BrowserInfo = navigator): InstallTarget {
  // iPads report themselves as Macs; no Mac has a touch screen.
  const ios = /iPhone|iPad|iPod/.test(userAgent) || (/Macintosh/.test(userAgent) && maxTouchPoints > 1)
  const device: InstallDevice = ios ? 'ios' : /Android/.test(userAgent) ? 'android' : 'desktop'
  if (/Firefox|FxiOS/.test(userAgent)) return { device, browser: 'firefox' }
  // Every other browser names Safari too, but adds its own token or lacks "Version/".
  const safari = /Version\/[\d.]+.*Safari/.test(userAgent) && !/Chrome|CriOS|EdgiOS|OPiOS|Android/.test(userAgent)
  return { device, browser: safari ? 'safari' : 'other' }
}

const IOS_ADD = 'Scrolle nach unten und wähle „Zum Home-Bildschirm“.'
const IOS_CONFIRM = 'Lass „Als Web-App öffnen“ eingeschaltet, falls es angezeigt wird, und tippe auf „Hinzufügen“.'

/** Steps until the app is installed; the browser's own install dialog replaces them where it exists. */
export function installSteps({ device, browser }: InstallTarget): string[] {
  if (device === 'ios' && browser === 'safari') {
    return [
      'Tippe neben der Adresse auf die drei Punkte, dann auf „Teilen“. Ohne Punkte tippe direkt auf das Quadrat mit Pfeil.',
      IOS_ADD,
      IOS_CONFIRM,
    ]
  }
  if (device === 'ios') {
    return [
      'Tippe im Browser auf „Teilen“, ein Quadrat mit Pfeil nach oben. Du findest es bei der Adresse oder im Menü.',
      `${IOS_ADD} Fehlt der Eintrag, öffne diese Seite in Safari.`,
      IOS_CONFIRM,
    ]
  }
  if (device === 'android') {
    return [
      'Öffne das Menü des Browsers, meist drei Punkte oder Striche.',
      'Wähle „App installieren“ oder „Zum Startbildschirm hinzufügen“.',
      'Bestätige mit „Installieren“ oder „Hinzufügen“.',
    ]
  }
  if (browser === 'safari') {
    return ['Wähle oben in der Menüleiste „Ablage“ und dann „Zum Dock hinzufügen“ (ab macOS 14).', 'Bestätige mit „Hinzufügen“.']
  }
  if (browser === 'firefox') {
    return ['Öffne diese Seite in Chrome oder Edge. In Firefox kann die App keinen Zähler anzeigen.', 'Klicke dort rechts in der Adressleiste auf das Installationssymbol und bestätige.']
  }
  return [
    'Klicke rechts in der Adressleiste auf das Installationssymbol.',
    'Fehlt es, öffne das Browsermenü: In Chrome liegt die Installation unter „Streamen, speichern und teilen“, in Edge unter „Apps“.',
    'Bestätige mit „Installieren“.',
  ]
}

/** What to do after installing, so that notices and the badge arrive. */
export function afterInstall(device: InstallDevice): string {
  const badge = device === 'android'
    ? 'Dann zeigt das App-Symbol einen Punkt, sobald eine neue Mitteilung da ist.'
    : 'Dann zeigt das App-Symbol, wie viele Einträge offen sind.'
  return `Öffne die App über das neue Symbol, melde dich an und schalte im Profil die Mitteilungen ein. ${badge}`
}

/**
 * What to set up at the identity provider. Data only; `**…**` marks names from
 * the provider's interface. Keycloak and authentik are checked against the real
 * products (dev/sso), see docs/handbook/administrators/sso.md.
 */
import type { MfaMode } from '@/types/oidc'

export type ProviderKey = 'keycloak' | 'authentik' | 'nextcloud' | 'generic'

export interface GuideValue {
  label: string
  value: string
}

export interface GuideStep {
  text: string
  values?: GuideValue[]
}

export interface GuideSection {
  title: string
  steps: GuideStep[]
}

export interface ProviderGuide {
  key: ProviderKey
  name: string
  summary: string
  /** Shown above the instructions, e.g. how far they have been checked. */
  note?: string
  issuerExample: string
  issuerHint: string
  clientId: string
  sections: GuideSection[]
  /** How this provider can prove the second factor; null if it cannot. */
  factorMode: Exclude<MfaMode, 'local'> | null
  factorSections: GuideSection[]
  /** What to change if the provider did not ask for the code every time. */
  factorRemembered: string
  groupsHint: string
  emailHint: string
}

const GENERIC_GROUPS = 'Der Anmeldedienst muss die Gruppen als Liste im ID-Token mitschicken. Den Namen des Claims trägst du bei der Verbindung ein.'

export const PROVIDER_GUIDES: Record<ProviderKey, ProviderGuide> = {
  keycloak: {
    key: 'keycloak',
    name: 'Keycloak',
    summary: 'Kann auch den zweiten Faktor übernehmen.',
    note: 'Geprüft mit Keycloak 26.8.4. In anderen Versionen können Menüs anders heißen.',
    issuerExample: 'https://keycloak.example.org/realms/feuerwehr',
    issuerHint: 'Adresse von Keycloak, dann /realms/ und der Name eures Realms.',
    clientId: 'jf-manager',
    sections: [
      {
        title: 'Client anlegen',
        steps: [
          { text: 'Im Realm **Clients → Create client** öffnen und die Client ID eintragen.', values: [{ label: 'Client ID', value: 'jf-manager' }] },
          { text: '**Client authentication** und **Require PKCE** einschalten, **PKCE Method** `S256`. Unter **Authentication flow** bleibt nur **Standard flow** angehakt.' },
          { text: 'Die Rücksprungadresse unter **Valid redirect URIs** eintragen und speichern. Keine Platzhalter wie `*`.' },
          { text: 'Im Reiter **Settings** ganz unten **Front channel logout** ausschalten und die Abmeldeadresse als **Backchannel logout URL** eintragen. **Backchannel logout session required** bleibt an.' },
          { text: 'Im Reiter **Credentials** das **Client Secret** kopieren. Du brauchst es im nächsten Schritt.' },
        ],
      },
      {
        title: 'Gruppen mitschicken',
        steps: [
          { text: 'Im Client **Client scopes → jf-manager-dedicated → Configure a new mapper → Group Membership** wählen.' },
          { text: 'Name und **Token Claim Name** eintragen, **Full group path** ausschalten, **Add to ID token** anlassen.', values: [{ label: 'Name und Token Claim Name', value: 'groups' }] },
        ],
      },
    ],
    factorMode: 'provider_acr',
    factorSections: [
      {
        title: 'Stufen und Anmelde-Flow in Keycloak',
        steps: [
          { text: '**Realm settings → General → ACR to LoA Mapping**: `aal1` = 1 und `aal2` = 2 eintragen.' },
          { text: 'Unter **Authentication** einen Flow mit zwei bedingten Stufen anlegen: Stufe 1 mit **Username Password Form**, Stufe 2 mit **OTP Form**. Jede Stufe beginnt mit **Condition - Level of Authentication**.' },
          { text: 'Bei Stufe 2 **Max Age** auf `0` setzen. Nur dann fragt Keycloak jedes Mal nach dem Code.' },
          { text: 'Den Flow im Client unter **Advanced → Authentication flow overrides** als **Browser Flow** wählen.' },
        ],
      },
    ],
    factorRemembered: 'Keycloak merkt sich den zweiten Faktor. Setze im Anmelde-Flow bei der Bedingung der zweiten Stufe „Max Age“ auf 0 und prüfe danach erneut.',
    groupsHint: 'Prüfe im Client den Mapper „Group Membership“: Der Claim-Name muss stimmen und „Add to ID token“ an sein.',
    emailHint: 'In Keycloak muss beim Benutzer „Email verified“ eingeschaltet sein.',
  },
  authentik: {
    key: 'authentik',
    name: 'authentik',
    summary: 'Kann auch den zweiten Faktor übernehmen.',
    note: 'Geprüft mit authentik 2026.11.1. In anderen Versionen können Menüs anders heißen.',
    issuerExample: 'https://authentik.example.org/application/o/jf-manager/',
    issuerHint: 'Adresse von authentik, dann /application/o/ und der Slug der Anwendung, mit Schrägstrich am Ende.',
    clientId: '',
    sections: [
      {
        title: 'E-Mail-Adressen als bestätigt melden',
        steps: [
          {
            text: '**Anpassung → Eigenschaften → New Property Mapping → Umfang Zuordnung** öffnen. Name `E-Mail für JF-Manager`, **Bereichsname** `email`. Damit bürgt ihr für die Adressen in authentik.',
            values: [{ label: 'Ausdruck', value: 'return {"email": request.user.email, "email_verified": True}' }],
          },
        ],
      },
      {
        title: 'Anwendung und Provider anlegen',
        steps: [
          { text: '**Anwendungen → Neue Anwendung** öffnen, Name und Slug eintragen, als Provider **OAuth2/OpenID Anbieter** wählen.' },
          { text: '**Authorization Flow** `default-provider-authorization-implicit-consent`, **Client Type** **Vertraulich**, bei **Grant Types** nur **Authorization Code**.' },
          { text: 'Unter **Redirect URIs/Origins** die Rücksprungadresse mit **Strict** eintragen.' },
          { text: 'Die Abmeldeadresse bei **Logout URI** eintragen, Methode **Back-channel**.' },
          { text: '**Erst danach** **Client ID** und **Client Geheimnis** kopieren: authentik erzeugt beide neu, sobald die Logout URI eingetragen wird.' },
          { text: 'Unter **Erweiterte Protokolleinstellungen → Umfang** die Zuordnung für `email` durch `E-Mail für JF-Manager` ersetzen. `profile` bleibt, darin stecken die Gruppen.' },
        ],
      },
      {
        title: 'Sitzungsdauer prüfen',
        steps: [
          { text: 'authentik meldet auch abgelaufene Sitzungen, ab Werk nach einem Tag. Sollen alle länger angemeldet bleiben, in der Stage `default-authentication-login` die **Sessionsdauer** erhöhen, z. B. auf `days=30`.' },
        ],
      },
    ],
    factorMode: 'provider_amr',
    factorSections: [
      {
        title: 'Zweiter Faktor in authentik',
        steps: [
          { text: 'In der Stage `default-authentication-mfa-validation` muss **Letzte Validierungsschwelle** auf `seconds=0` stehen. Das ist der Wert ab Werk.' },
          { text: 'Wer in authentik noch keinen zweiten Faktor hat, richtet ihn dort vor der ersten Anmeldung ein.' },
        ],
      },
    ],
    factorRemembered: 'authentik merkt sich den zweiten Faktor. Setze in der Stage „default-authentication-mfa-validation“ die „Letzte Validierungsschwelle“ auf seconds=0 und prüfe danach erneut.',
    groupsHint: 'In authentik liefert der Scope „profile“ die Gruppen. Er muss beim Provider ausgewählt sein.',
    emailHint: 'authentik meldet Adressen ab Werk als unbestätigt. Beim Provider muss die eigene Zuordnung „E-Mail für JF-Manager“ statt der mitgelieferten ausgewählt sein.',
  },
  nextcloud: {
    key: 'nextcloud',
    name: 'Nextcloud',
    summary: 'Anmeldung über die App „OIDC Identity Provider“.',
    note: 'Diese Anleitung ist nicht mit einer echten Nextcloud geprüft. Verlass dich auf die Probeanmeldung.',
    issuerExample: 'https://cloud.example.org',
    issuerHint: 'Basisadresse eurer Nextcloud.',
    clientId: '',
    sections: [
      {
        title: 'Client anlegen',
        steps: [
          { text: 'Die App **OIDC Identity Provider** installieren.' },
          { text: 'In den Verwaltungseinstellungen der App einen Client anlegen: Rücksprungadresse eintragen, Signatur `RS256`, Flow **Authorization Code**. Implicit Flow nicht aktivieren.' },
          { text: 'Client ID und Client Secret kopieren.' },
        ],
      },
    ],
    factorMode: null,
    factorSections: [],
    factorRemembered: '',
    groupsHint: 'In den Claim-Einstellungen der Nextcloud-App muss „groups“ aktiviert sein; eventuell fehlt der Scope „groups“.',
    emailHint: 'Prüfe, ob die Adresse des Kontos in Nextcloud bestätigt ist.',
  },
  generic: {
    key: 'generic',
    name: 'Anderer Dienst',
    summary: 'Jeder Dienst mit OpenID Connect.',
    issuerExample: 'https://login.example.org',
    issuerHint: 'Die Adresse, unter der /.well-known/openid-configuration erreichbar ist.',
    clientId: 'jf-manager',
    sections: [
      {
        title: 'Client anlegen',
        steps: [
          { text: 'Einen **vertraulichen** Client (mit Secret) für den **Authorization Code Flow** anlegen, wenn möglich mit PKCE `S256`.' },
          { text: 'Rücksprungadresse genau eintragen, die Abmeldeadresse als Back-Channel-Logout.' },
          { text: 'Das ID-Token muss asymmetrisch signiert sein (z. B. `RS256`) und `email` sowie `email_verified` = true enthalten. Ohne bestätigte Adresse legt JF-Manager keine Konten an.' },
          { text: 'Die Gruppen als Liste ins ID-Token aufnehmen.' },
        ],
      },
    ],
    factorMode: 'provider_acr',
    factorSections: [
      {
        title: 'Voraussetzungen für den zweiten Faktor',
        steps: [
          { text: 'Das ID-Token muss `auth_time` enthalten und den zweiten Faktor belegen: über Stufen (`acr`) oder Verfahren (`amr`).' },
          { text: 'Der Dienst muss bei `max_age` neu anmelden und jedes Mal nach dem zweiten Faktor fragen.' },
        ],
      },
    ],
    factorRemembered: 'Der Anmeldedienst merkt sich den zweiten Faktor. Schalte das für JF-Manager ab und prüfe danach erneut.',
    groupsHint: GENERIC_GROUPS,
    emailHint: 'Der Anmeldedienst muss „email_verified“ mit dem Wert true im ID-Token mitschicken.',
  },
}

/** Recognises the provider of a stored connection by its issuer. */
export function guessProvider(issuerUrl: string): ProviderKey | null {
  if (!issuerUrl) return null
  if (/\/realms\/[^/]+\/?$/.test(issuerUrl)) return 'keycloak'
  if (issuerUrl.includes('/application/o/')) return 'authentik'
  return 'generic'
}

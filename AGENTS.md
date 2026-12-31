# AGENTS.md – Arbeitsregeln für Coding-Agents im JF-Manager

Diese Datei gilt für alle Agents (Claude Code, Copilot, Codex …). Sie beschreibt, **wie** im Projekt gearbeitet wird und **welche Architekturregeln nicht verhandelbar sind**. Details stehen in `docs/architecture/`; bei Widerspruch zwischen dieser Datei, der Doku und dem Code zuerst den Code prüfen und die Abweichung im PR benennen, statt still einer Seite zu folgen.

## Projekt in einem Absatz

JF-Manager verwaltet Jugendfeuerwehren und vergleichbare Organisationen (Vereine, Einsatzabteilungen): Mitglieder, Eltern, Portal, Teilnahme, Inventar, Bestellungen, Qualifikationen, Dienstbuch und Übungsplanung. Die Anwendung läuft öffentlich im Internet und verarbeitet sensible Daten von Minderjährigen. Mehrere Abteilungen teilen sich eine Installation und sind strikt voneinander getrennt.

- **Backend:** Django 5.2, DRF, PostgreSQL (SQLite nur für schnelle lokale Tests), RQ-Worker über Redis, `pipenv` (`backend/Pipfile`).
- **Frontend:** Vue 3, TypeScript (strict), Pinia (Composition API), PrimeVue, Vite (`frontend/`).
- **Betrieb:** ausschließlich über `jfctl` (`docs/operations/ops-jfctl.md`).

## Architektur-Leitplanken (verbindlich)

### 1. Das Backend entscheidet über Rechte – immer

- Jeder Endpunkt prüft Anmeldung **und** Recht serverseitig. Das Frontend blendet nur aus; es ist nie die Sicherheitsgrenze.
- DRF-Standard: `StaffAccountRequired` (sperrt Portalkonten) plus `CustomDefaultPermissions` (nur Django-Modellrechte). Abteilungsrollen wertet erst `DepartmentRoleModelPermissions` aus; `BasePermissionedViewSet` bringt sie mit. Andere `permission_classes` nur mit Begründung im Code.
- Abteilungsdaten laufen über `departments.mixins.DepartmentScopeViewSetMixin` bzw. eigene Queryset-Helfer nach dem Muster `inventory/api/access.py`.
- **Sichtbarkeit darf breiter sein als Änderbarkeit:** zentrale Datensätze (`department=NULL`) dürfen sichtbar sein, Schreiben bleibt bei der besitzenden Abteilung.
- Organisationsweiter Zugriff (`can_access_all_departments`) erteilt **keine** Modellrechte; Abteilungsrollen wirken nur in ihrer Abteilung; `is_staff` allein gewährt nichts.
- Der `department`-Parameter aus dem Frontend ist Kontext, keine Rechteaussage. Fehlende oder manipulierte Parameter dürfen nie mehr Rechte ergeben.
- Jeder neue oder geänderte Endpunkt bekommt Tests für: anonym, fehlendes Recht, fremde Abteilung, berechtigter Fall.
- Referenz: `docs/architecture/departments-and-permissions.md`, `docs/planning/role-permission-manifest.md`.

### 2. Anmeldung: nur Cookie-Sitzungen

- Sitzung + CSRF (`users.session_auth.SessionAuthentication`), MFA und Passkeys. **Kein JWT, keine Token-Anmeldung, keine API-Keys** – auch nicht „nur für einen Test“ oder ein Skript.
- **Ausnahme 1: das Kalender-Abo** (`participation/calendar_feed.py`). Kalender-Apps können sich nicht anmelden, deshalb ist dort die Adresse das Geheimnis. Sie liefert genau eine Datei mit den eigenen Diensten, nur lesend, ohne Namen und Gründe, und ist keine Anmeldung für andere Endpunkte. Gespeichert wird nur der Hash, die Adresse ist einzeln widerrufbar und für die Organisation abschaltbar (Standard: aus). Dieselben Schutzregeln gelten für den **Kalender-Link einer Abteilung** (`participation/department_calendar.py`) für Systeme wie Alamos FE2: Anlegen nur mit eigenem Recht ab Abteilungsjugendwart, Inhalt sind Titel, Zeit, Ort und Beschreibung veröffentlichter Übungen, nie Antworten oder Teilnehmende. Darüber hinaus wird die Ausnahme nicht erweitert und nicht als Muster für weitere Adressen genutzt.
- **Ausnahme 2: das SCIM-Token** des Identity Providers, gültig nur unter `/api/v1/scim/v2/` und nur in den Grenzen von `docs/architecture/adr-scim-machine-access.md`. Weitere Ausnahmen gibt es nicht; weitere Maschinenzugänge brauchen eine eigene ADR.

### 3. Backend-Schichten

```
backend/{app}/
├── api/
│   ├── viewsets/      # dünne DRF-ViewSets: Rechte, Serializer, Aufruf der Fachlogik
│   ├── serializers/   # je Aktion passende Serializer
│   ├── filters.py
│   └── permissions.py
├── services/          # Fachlogik, Zustandsübergänge, Transaktionen
├── models/
└── tests/
```

- ViewSets bleiben dünn. Fachregeln, Zustandsübergänge und alles, was mehrere Modelle in einer Transaktion ändert, gehören in Services bzw. Fachmodule, nicht in ViewSets oder Serializer.
- Zustandsautomaten nur über ihren Service ändern (z. B. Bestellstatus über `orders.notifications.OrderWorkflowService`).
- Neue Endpunkte: ViewSet in `{app}/api/viewsets/`, Basis `BasePermissionedViewSet` (`jf_manager_backend/mixins.py`), Registrierung in `jf_manager_backend/rest_urls.py`, eigene Aktionen per `@action`. Referenzimplementierung: `backend/orders/api/`.
- Listen sind paginiert (`LimitOffsetPagination`, `{count, next, previous, results}`).
- Seiteneffekte (E-Mail, Push, Sync) laufen asynchron über den RQ-Worker bzw. die vorhandenen Producer/Dispatcher in `notifications/`, nicht synchron im Request.
- **Bestehende Abweichungen:** `portal/`, `participation/` und `notifications/` nutzen `APIView`s in `*views.py` und eigene `urls.py`; einzelne `APIView`s gibt es auch in `users/` (Sitzung, MFA, OIDC), `privacy/` und `jf_manager_backend/`. Dort im vorhandenen Stil weiterarbeiten und nicht in derselben Änderung umbauen. Neue Apps folgen dem obigen Schema.
- `views.py` mit Django-Templates ist Altbestand: keine neuen Template-Views.
- Jede Modelländerung mit Migration; Migrationen nicht von Hand editieren. Kein OpenAPI-Schema ins Repository einchecken (wird zur Laufzeit erzeugt).

### 4. Frontend-Schichten

```
frontend/src/
├── types/<domäne>.ts        # Schnittstellen, PaginatedResponse<T>
├── api/<domäne>.ts          # HTTP über api/index.ts (Sitzung, CSRF, Abteilungskontext)
├── stores/<domäne>.ts       # Pinia, defineStore('x', () => { … }), Lade-/Fehlerzustand
├── composables/             # wiederverwendbare UI-Logik ohne eigenen Datenbesitz
├── utils/                   # reine Hilfsfunktionen
├── views/                   # Routenseiten, setzen Organismen zusammen
└── components/<domäne>/{atoms,molecules,organisms}/
```

- Datenfluss: Komponente → Store-Aktion → `api/` → Backend. **Neue Komponenten rufen `api/` nicht direkt auf**; bestehende Direktaufrufe (Altbestand) nicht vermehren, beim Anfassen gern in den Store ziehen.
- Store-Zustand nur über Store-Aktionen ändern. Bei Listen `response.data.results` übernehmen.
- Typisierte Props/Emits (`defineProps<Props>()`, `defineEmits<{…}>()`); kein `any` außer an Integrationsgrenzen.
- Keine Mockdaten in Komponenten.

Muster (Referenz: `frontend/src/api/orders.ts`, `frontend/src/stores/orders.ts`):

```typescript
// api/orders.ts – nur HTTP, keine Logik
export const ordersApi = {
  list: (params?: OrderListParams) =>
    apiClient.get<PaginatedResponse<Order>>('/orders/', { params }),
}

// stores/orders.ts – Zustand, Laden, Fehler
export const useOrdersStore = defineStore('orders', () => {
  const orders = ref<Order[]>([])
  const loading = ref(false)
  const error = ref<string | null>(null)

  async function fetchOrders(params?: OrderListParams) {
    loading.value = true
    error.value = null
    try {
      orders.value = (await ordersApi.list(params)).data.results // nicht .data
    } catch (e) {
      error.value = getApiErrorMessage(e, 'Bestellungen konnten nicht geladen werden') // utils/apiError.ts
    } finally {
      loading.value = false
    }
  }
  return { orders, loading, error, fetchOrders }
})
```

### 5. Code-Stil: Guard Clauses statt verschachtelter Prüfungen

Gilt für neuen und angefassten Code. Vorbedingungen und Fehlerfälle werden zuerst geprüft und sofort mit `return`, `raise` oder `continue` verlassen; der Normalfall folgt danach ohne zusätzliche Einrückung. Verschachtelte `if`-Ketten für Vorbedingungen werden nicht neu geschrieben.

## Prüfen vor Abschluss

Passende Prüfungen ausführen und das Ergebnis nennen, auch Fehlschläge und Ausgelassenes.

- Backend (`cd backend`):
  - `pipenv run ruff check .`
  - `pipenv run python manage.py test <modul>`, z. B. `orders.tests`. Immer mit Modul: Ohne scheitert der Lauf an `inventory/tests.py` neben `inventory/tests/`. Alle Module stehen in `.github/workflows/ci.yml`.
  - Bei Modelländerungen: `pipenv run python manage.py makemigrations --check --dry-run`
- Frontend (`cd frontend`):
  - `npm run type-check`
  - `npm run lint -- --no-fix`
  - `npm run test:unit -- --run [datei]`
  - `npm run test:e2e` bei Änderungen an Mitgliedertabelle, Einstellungen, Personen oder Rollen (Browser, eigene Demodatenbank; siehe `docs/getting-started.md`)
- Lokal läuft SQLite, in der CI PostgreSQL 17. Sortierung mit NULL und Nebenläufigkeit können deshalb erst dort scheitern.
- `ruff format` nur auf geänderte Dateien, nie auf ganze Apps (schreibt Migrationen um).

## Weitere Projektregeln

- Vor jedem Tag `vX.Y.Z` braucht `CHANGELOG.md` einen Abschnitt `## [X.Y.Z] – Datum`; er wird zur Releasebeschreibung.
- Neue Funktionen ergänzen die Demodaten (`seed_demo`) mit fiktiven Personen.
- Oberfläche: DES-01-Tokens, Status nie nur über Farbe, Touchflächen ≥ 44 px, mobil zuerst.

## Sprache

- Antworten, Rückfragen, Zusammenfassungen und Statusmeldungen an die Nutzerin bzw. den Nutzer schreibt der Agent auf **Deutsch**.
- Ebenfalls Deutsch: PR-Titel und -Beschreibungen, Dokumentation unter `docs/`, Changelog sowie alle Texte in der Oberfläche, in E-Mails und Fehlermeldungen.
- Englisch bleibt, wo das Projekt es schon nutzt: Bezeichner im Code, Code-Kommentare, Commit-Nachrichten im Conventional-Commits-Stil (`feat(members): …`) und englische Bestandsdokumente.

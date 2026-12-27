# Single Sign-On mit Keycloak oder authentik

Mit Single Sign-On (SSO) melden sich eure Leute in JF-Manager mit dem Konto an, das sie bei eurem Anmeldedienst schon haben. Diese Seite führt durch die Einrichtung mit **Keycloak** und **authentik**. Wer den zweiten Faktor ebenfalls dort prüfen lassen will, findet die nötigen Schritte jeweils mit dabei.

Die Anleitung ist mit Keycloak 26.8.4 und authentik 2026.11.1 durchgespielt. In anderen Versionen können Menüs anders heißen. Keycloak zeigt seine Verwaltung ab Werk auf Englisch, authentik richtet sich nach der Sprache des Browsers.

## Vorbereitung

- Ihr braucht ein Verwaltungskonto beim Anmeldedienst und ein Konto in JF-Manager, das die Einstellungen ändern darf.
- **Lokales Administrationskonto behalten.** Fällt der Anmeldedienst aus, kommt ihr nur damit noch hinein.
- Der Anmeldedienst muss über HTTPS erreichbar sein, auch vom Server von JF-Manager aus.
- Legt beim Anmeldedienst Gruppen an, nach denen JF-Manager Rollen vergeben soll. In den Beispielen heißen sie `jf-wache1`, `jf-wache2`, `jf-jugendwart` und `jf-admin`.

In den Bildern stehen Testadressen. Ersetzt sie durch eure eigenen:

| Im Bild | Bei euch |
| --- | --- |
| `jf.localhost` | Adresse von JF-Manager |
| `keycloak.localhost`, `authentik.localhost` | Adresse eures Anmeldedienstes |
| `feuerwehr` | Name eures Keycloak-Realms |
| `jugendfeuerwehr` | Slug eurer authentik-Anwendung |

### Der Assistent in JF-Manager

Unter **Einstellungen → Anmeldung & Sicherheit → Single Sign-On → Einrichtung starten** führt JF-Manager in sieben Schritten durch die Einrichtung. Er zeigt für euren Anmeldedienst, was dort einzutragen ist, prüft die Verbindung und lässt euch eine Anmeldung ausprobieren. Bis zum letzten Schritt ändert sich für eure Leute nichts.

![Assistent, Auswahl des Anmeldedienstes](../images/sso-jf-keycloak-auswahl.png)

Wählt im ersten Schritt euren Anmeldedienst. Im zweiten stehen die Angaben, die ihr dort braucht, mit Knöpfen zum Kopieren. Lasst dieses Fenster offen und richtet nebenher den Anmeldedienst ein. Diese Seite zeigt die Stellen im Bild.

Zwei Adressen kommen dabei vor; der Schrägstrich am Ende gehört dazu:

- **Rücksprungadresse** `https://EURE-DOMAIN/api/v1/auth/oidc/callback/`: für die Anmeldung nötig.
- **Abmeldeadresse** `https://EURE-DOMAIN/api/v1/auth/oidc/backchannel-logout/`: Endet eine Sitzung beim Anmeldedienst, meldet er das JF-Manager, und die Person ist auch dort abgemeldet. Der Anmeldedienst muss JF-Manager dafür über HTTPS erreichen.

<a id="zweiter-faktor"></a>

## Wer prüft den zweiten Faktor?

| Möglichkeit | Was das für eure Leute heißt | Zusätzlicher Aufwand |
| --- | --- | --- |
| **JF-Manager** (Standard) | Wer einen zweiten Faktor braucht, richtet ihn zusätzlich in JF-Manager ein. | keiner |
| **Anmeldedienst** | Der zweite Faktor aus Keycloak oder authentik genügt. | Freischaltung auf dem Server und die Schritte mit dem Hinweis „nur für den zweiten Faktor“ |

Welche Konten einen zweiten Faktor brauchen, entscheidet in beiden Fällen JF-Manager anhand der Rollen. Soll der Anmeldedienst prüfen, muss das Serverteam es einmal freischalten:

```sh
sudo jfctl config set OIDC_ALLOW_MFA_DELEGATION true
sudo jfctl restart
```

Überlasst das nur einem Anmeldedienst, den ihr selbst betreibt oder dem ihr vertraut: Wer ihn verwaltet, kann sich damit Zugang zu JF-Manager verschaffen.

Ihr könnt auch mit dem Standard beginnen und den zweiten Faktor später umstellen.

<a id="keycloak"></a>

## Keycloak einrichten

### 1. Client anlegen

1. In eurem Realm **Clients → Create client** öffnen. Als **Client ID** `jf-manager` eintragen und mit **Next** weiter.
2. **Client authentication** und **Require PKCE** einschalten, als **PKCE Method** `S256` wählen. Unter **Authentication flow** bleibt nur **Standard flow** angehakt.

    ![Keycloak, Schritt Capability config: Client authentication an, nur Standard flow, PKCE mit S256](../images/sso-keycloak-client.png)

3. Im nächsten Schritt die Rücksprungadresse unter **Valid redirect URIs** eintragen und speichern. Keine Platzhalter wie `*` verwenden.

    ![Keycloak, Schritt Login settings mit der Rücksprungadresse von JF-Manager](../images/sso-keycloak-redirect.png)

4. Im Reiter **Credentials** das **Client Secret** kopieren. Es gehört später in JF-Manager und sonst nirgends hin.

    ![Keycloak, Reiter Credentials mit dem verdeckten Client Secret](../images/sso-keycloak-secret.png)

5. Im Reiter **Settings** ganz unten bei **Logout settings** **Front channel logout** ausschalten, die Abmeldeadresse als **Backchannel logout URL** eintragen und speichern. **Backchannel logout session required** bleibt eingeschaltet.

    ![Keycloak, Logout settings mit der Abmeldeadresse von JF-Manager](../images/sso-keycloak-logout.png)

### 2. Gruppen mitschicken

1. Im Client den Reiter **Client scopes** öffnen und **jf-manager-dedicated** anklicken.
2. **Configure a new mapper → Group Membership** wählen.
3. Bei **Name** und **Token Claim Name** `groups` eintragen, **Full group path** ausschalten und **Add to ID token** eingeschaltet lassen.

    ![Keycloak, Group-Membership-Mapper mit dem Claim groups und ausgeschaltetem Gruppenpfad](../images/sso-keycloak-groups.png)

Bleibt **Full group path** an, schickt Keycloak `/jf-wache1` statt `jf-wache1`, und die Zuordnung in JF-Manager greift nicht.

Soll JF-Manager den zweiten Faktor selbst prüfen, seid ihr in Keycloak fertig. Weiter mit [JF-Manager einrichten](#jf-manager).

### 3. Stufen benennen (nur für den zweiten Faktor)

Keycloak unterscheidet Anmeldungen nach Stufen. Tragt unter **Realm settings → General** bei **ACR to LoA Mapping** zwei Zeilen ein und speichert:

| ACR | LoA | Bedeutung |
| --- | --- | --- |
| `aal1` | `1` | nur Passwort |
| `aal2` | `2` | Passwort und zweiter Faktor |

![Keycloak, Realm settings: ACR to LoA Mapping mit aal1 gleich 1 und aal2 gleich 2](../images/sso-keycloak-loa.png)

### 4. Anmelde-Flow anlegen (nur für den zweiten Faktor)

Der Flow fragt das Passwort immer ab und den Code nur dann, wenn JF-Manager die zweite Stufe verlangt. So sieht er am Ende aus:

![Keycloak, fertiger Flow mit Cookie, Anmeldung und den beiden Stufen](../images/sso-keycloak-flow.png)

1. Unter **Authentication → Create flow** den Flow `jf-manager-anmeldung` anlegen.
2. Über **Add execution** den Schritt **Cookie** hinzufügen und auf **Alternative** stellen.
3. Über **Add sub-flow** `Anmeldung` hinzufügen und auf **Alternative** stellen.
4. In der Zeile `Anmeldung` über **+** die Sub-Flows `Stufe 1` und `Stufe 2` anlegen, beide auf **Conditional**.
5. In jeder Stufe über **+ → Add condition** die Bedingung **Condition - Level of Authentication** hinzufügen, auf **Required** stellen und über das Zahnrad einstellen:

    | | Level of Authentication (LoA) | Max Age |
    | --- | --- | --- |
    | `Stufe 1` | `1` | `36000` (10 Stunden) |
    | `Stufe 2` | `2` | `0` |

    ![Keycloak, Bedingung der zweiten Stufe mit LoA 2 und Max Age 0](../images/sso-keycloak-condition.png)

6. Unter die Bedingung in `Stufe 1` über **+ → Add execution** das **Username Password Form** setzen, in `Stufe 2` das **OTP Form**. Beide sind **Required**.

Achtet auf die Einrückung: Bedingung und Formular müssen **innerhalb** ihrer Stufe liegen.

### 5. Flow dem Client zuweisen (nur für den zweiten Faktor)

Im Client **jf-manager** den Reiter **Advanced** öffnen, ganz unten bei **Authentication flow overrides** als **Browser Flow** `jf-manager-anmeldung` wählen und diesen Abschnitt speichern. Andere Anwendungen in eurem Realm behalten ihre bisherige Anmeldung.

![Keycloak, Authentication flow overrides mit dem neuen Browser Flow](../images/sso-keycloak-override.png)

Wer in Keycloak noch keinen zweiten Faktor hat, richtet ihn bei der ersten Anmeldung ein, die ihn verlangt. Keycloak führt durch die Einrichtung.

Weiter mit [JF-Manager einrichten](#jf-manager).

<a id="authentik"></a>

## authentik einrichten

### 1. E-Mail-Adressen als bestätigt melden

authentik meldet E-Mail-Adressen ab Werk als unbestätigt. JF-Manager legt damit keine neuen Konten an. Deshalb braucht ihr eine eigene Zuordnung:

1. **Anpassung → Eigenschaften → New Property Mapping** öffnen und **Umfang Zuordnung** wählen.
2. Als Namen `E-Mail für JF-Manager` und als **Bereichsname** `email` eintragen.
3. Als **Ausdruck** übernehmen:

    ```python
    return {"email": request.user.email, "email_verified": True}
    ```

![authentik, neue Umfang-Zuordnung mit Bereichsname email und dem Ausdruck](../images/sso-authentik-email.png)

Damit bürgt ihr für die Adressen in authentik. Verwendet die Zuordnung nur, wenn eure Organisation die Adressen pflegt und niemand seine eigene ungeprüft ändern kann.

### 2. Anwendung und Provider anlegen

1. **Anwendungen → Anwendungen → Neue Anwendung** öffnen. Name und **Slug** eintragen; der Slug wird Teil der Issuer-URL.

    ![authentik, Assistent mit Anwendungsname und Slug](../images/sso-authentik-app.png)

2. Als Provider **OAuth2/OpenID Anbieter** wählen.
3. Als **Authorization Flow** `default-provider-authorization-implicit-consent` wählen. **Client Type** bleibt **Vertraulich**.
4. Bei **Grant Types** nur **Authorization Code** angehakt lassen. Unter **Redirect URIs/Origins** einen Eintrag hinzufügen, **Strict** und **Autorisierung** lassen und die Rücksprungadresse eintragen.

    ![authentik, nur Authorization Code angehakt, darunter die Rücksprungadresse](../images/sso-authentik-redirect.png)

5. Bei **Logout URI** die Abmeldeadresse eintragen. Als **Methode zum Abmelden** bleibt **Back-channel** gewählt.

    ![authentik, Logout URI mit der Abmeldeadresse, Methode Back-channel](../images/sso-authentik-logout.png)

6. **Erst jetzt** nach oben scrollen und **Client ID** und **Client Geheimnis** für JF-Manager kopieren. authentik erzeugt beide neu, sobald ihr die Logout URI eintragt.

    ![authentik, Provider mit Authorization Flow, Client ID und verdecktem Client-Geheimnis](../images/sso-authentik-provider.png)

7. **Erweiterte Protokolleinstellungen** aufklappen. Unter **Umfang** rechts `authentik default OAuth Mapping: OpenID 'email'` entfernen und dafür `E-Mail für JF-Manager` hinzufügen. Die Einträge für `openid` und `profile` bleiben; `profile` liefert auch die Gruppen.

    ![authentik, ausgewählte Scopes mit der eigenen E-Mail-Zuordnung](../images/sso-authentik-scopes.png)

8. **Bindings konfigurieren** könnt ihr überspringen oder nutzen, um die Anwendung auf bestimmte Gruppen zu beschränken. Zum Schluss **Anwendung erstellen**.

### 3. Zweiten Faktor jedes Mal abfragen (nur für den zweiten Faktor)

Unter **Flows und Stages → Stages** die Stage `default-authentication-mfa-validation` bearbeiten. Bei **Letzte Validierungsschwelle** muss `seconds=0` stehen. Das ist der Wert ab Werk.

![authentik, Stage zur Prüfung des zweiten Faktors mit der Schwelle seconds=0](../images/sso-authentik-stage.png)

Mit einem höheren Wert merkt sich authentik den zweiten Faktor und meldet JF-Manager nur noch das Passwort. Konten, die einen zweiten Faktor brauchen, kommen dann nicht hinein. Verwendet ihr einen eigenen Anmelde-Flow, prüft dessen Stage.

Der Wert gilt für alle Anwendungen, die denselben Anmelde-Flow verwenden. Wer in authentik noch keinen zweiten Faktor hat, muss ihn vor der ersten Anmeldung an JF-Manager dort einrichten.

### 4. Sitzungsdauer festlegen

authentik meldet JF-Manager auch **abgelaufene** Sitzungen. Ab Werk ist das nach einem Tag der Fall: Mit eingetragener Abmeldeadresse müssten sich eure Leute dann täglich neu anmelden.

Sollen sie länger angemeldet bleiben, unter **Flows und Stages → Stages** die Stage `default-authentication-login` bearbeiten und die **Sessionsdauer** erhöhen, zum Beispiel auf `days=30`.

![authentik, Stage zur Anmeldung mit der Sessionsdauer days=30](../images/sso-authentik-sitzung.png)

Auch dieser Wert gilt für alle Anwendungen mit demselben Anmelde-Flow. Wählt ihn kürzer, wenn dort auch gemeinsam genutzte Computer angemeldet sind.

<a id="jf-manager"></a>

## JF-Manager einrichten

Weiter geht es im Assistenten mit Schritt 3. Ihr könnt ihn jederzeit verlassen und später fortsetzen; Gespeichertes bleibt erhalten.

### 1. Verbindung prüfen

| Feld | Keycloak | authentik |
| --- | --- | --- |
| **Issuer URL** | `https://EUER-KEYCLOAK/realms/EUER-REALM` | `https://EUER-AUTHENTIK/application/o/EUER-SLUG/` |
| **Client ID** | `jf-manager` | aus dem Provider kopiert |
| **Client Secret** | aus dem Reiter **Credentials** | **Client Geheimnis** aus dem Provider |
| **Name auf dem Anmeldeknopf** | Name, den eure Leute kennen | Name, den eure Leute kennen |

Tragt zuerst die Issuer URL ein und klickt auf **Dienst prüfen**. JF-Manager zeigt, was der Anmeldedienst kann. „Nicht vorhanden“ ist kein Fehler: Darunter steht, wofür es gebraucht würde. Danach die übrigen Felder ausfüllen und **Prüfen und speichern**.

![Assistent, Verbindung zu Keycloak nach der Prüfung](../images/sso-jf-keycloak.png)

*Keycloak.*

![Assistent, Verbindung zu authentik nach der Prüfung](../images/sso-jf-authentik.png)

*authentik meldet keine Stufen und kein PAR. Beides ist hier nicht nötig.*

### 2. Anmeldung ausprobieren

Erst jetzt zeigt sich, ob Client ID und Secret stimmen. Meldet euch im neuen Fenster mit einem Konto des Anmeldedienstes an, am besten mit einem aus euren JF-Gruppen. JF-Manager legt dabei **kein Konto an und vergibt keine Rollen**. Ihr bleibt mit eurem eigenen Konto angemeldet.

![Assistent, Ergebnis der Probeanmeldung mit der gelieferten Gruppe](../images/sso-jf-keycloak-probe.png)

Das Ergebnis zeigt, was bei einer echten Anmeldung passieren würde und welche Gruppen ankommen. Unter **Was der Anmeldedienst geschickt hat** stehen die Einzelheiten. JF-Manager speichert sie nicht dauerhaft.

### 3. Gruppen zuordnen

Hier legt ihr fest, welche Gruppe des Anmeldedienstes welche Abteilung und Rollen bekommt. Gruppen aus der Probeanmeldung lassen sich mit **Zuordnen** übernehmen. Tragt ihr sie von Hand ein, muss die Schreibweise genau stimmen, auch bei Groß- und Kleinschreibung.

![Assistent, Zuordnung von drei Gruppen zu Abteilungen und Rollen](../images/sso-jf-keycloak-gruppen.png)

- **Entzug beim Verlassen** nimmt die Rolle bei der nächsten Anmeldung zurück, wenn die Person nicht mehr in der Gruppe ist.
- Vergibt eine Rolle Verwaltungsrechte, warnt JF-Manager: Wer beim Anmeldedienst diese Gruppe pflegt, vergibt damit auch die Rechte.

Von Hand vergebene Rollen bleiben unabhängig davon bestehen. Woher eine Rolle stammt, zeigt [Rollen zuweisen und prüfen](roles.md).

Zwei weitere Einstellungen stehen außerhalb des Assistenten unter **Einstellungen → Anmeldung & Sicherheit → Single Sign-On**:

- **Gruppen-Mapping voraussetzen** lässt nur Personen hinein, für die mindestens eine Zuordnung passt. Ohne diese Einstellung kann sich jedes Konto des Anmeldedienstes anmelden, hat dann aber keine Rolle.
- Mitglieder der **Admin-Gruppe** werden in JF-Manager Superuser und dürfen alles. Lasst das Feld leer, wenn ihr das nicht über den Anmeldedienst steuern wollt.

### 4. Zweiten Faktor festlegen

Soll JF-Manager den zweiten Faktor selbst prüfen, geht es einfach **weiter**. Die andere Auswahl ist erst nach der [Freischaltung auf dem Server](#zweiter-faktor) möglich:

- **Keycloak:** „Anmeldedienst mit Stufen (acr)“. Die Werte `aal1` und `aal2` sind vorbelegt und passen zur Anleitung oben.
- **authentik:** „Anmeldedienst mit Verfahren (amr)“. Mehr ist nicht einzustellen.

Bevor sich das speichern lässt, verlangt JF-Manager **zwei Prüfungen** nacheinander mit demselben Konto. Es muss beim Anmeldedienst einen zweiten Faktor haben. Zwischen den Prüfungen liegt eine kurze Pause.

![Assistent, beide Prüfungen des zweiten Faktors bestanden, Frage nach der Codeabfrage](../images/sso-jf-authentik-faktor-geprueft.png)

Danach fragt der Assistent, ob ihr **beide Male** einen Code eingeben musstet. Antwortet ehrlich: JF-Manager kann das nicht sehen. Hat sich der Anmeldedienst den Code gemerkt, genügt jemandem ein fremder, noch angemeldeter Browser. Bei „Nein“ steht dort, welcher Wert zu ändern ist.

Ändert ihr später die Issuer URL, die Client ID oder die Stufen, sind die beiden Prüfungen erneut nötig.

### 5. Einschalten

Der letzte Schritt fasst zusammen, ob alles geprüft ist und ob ein lokales Administrationskonto als Notzugang bereitsteht. **SSO einschalten** zeigt den neuen Knopf auf der Anmeldeseite.

![Assistent, Zusammenfassung vor dem Einschalten](../images/sso-jf-keycloak-aktivieren.png)

<a id="pruefen"></a>

## Prüfen

Meldet euch in einem privaten Browserfenster an und bleibt im ersten Fenster angemeldet, falls etwas nicht passt. Auf der Anmeldeseite steht jetzt der neue Knopf:

![Anmeldeseite mit dem Knopf für die Anmeldung über Keycloak](../images/sso-jf-anmeldung.png)

1. **Normales Konto:** Die Anmeldung klappt, Abteilung und Rollen stimmen.
2. **Verwaltungskonto:** Prüft der Anmeldedienst den zweiten Faktor, fragt er bei jeder Anmeldung danach.
3. **Sensible Aktion**, etwa eine Rolle ändern: Prüft der Anmeldedienst den zweiten Faktor, bittet JF-Manager nach einigen Minuten um eine Bestätigung dort. Dafür öffnet sich ein neues Fenster. Danach schließt es sich, und JF-Manager führt die Aktion von selbst aus.
4. **Entzug:** Person aus einer Gruppe entfernen, neu anmelden und die Rolle prüfen.
5. **Abmeldung:** Beim Anmeldedienst abmelden, dann JF-Manager neu laden. Nach wenigen Sekunden erscheint dort die Anmeldeseite.

![Dialog Aktion bestätigen mit dem Knopf Beim Anmeldedienst bestätigen](../images/sso-jf-bestaetigen.png)

Wie lange eine Bestätigung gilt und wann der zweite Faktor erneut nötig ist, stellt ihr unter **Einstellungen → Anmeldung & Sicherheit → Sitzungen** ein.

Erst wenn alles klappt, solltet ihr im letzten Schritt des Assistenten **Lokalen Login ausblenden** aktivieren.

<a id="fehler"></a>

## Wenn es nicht klappt

| Meldung oder Verhalten | Ursache und Abhilfe |
| --- | --- |
| Der Anmeldedienst meldet eine ungültige Redirect-URI | Rücksprungadresse genau vergleichen: `https`, Domain, Schrägstrich am Ende. |
| Der Identity Provider bzw. OIDC Provider ist „nicht erreichbar“ | Im Assistenten **Dienst prüfen** und danach die Probeanmeldung wiederholen. Sie zeigt, ob die Issuer URL, die Verbindung oder das Client Secret das Problem ist. |
| „Für dieses Konto ist keine Anmeldung möglich.“ | Entweder fehlt eine bestätigte E-Mail-Adresse (authentik: eigene Zuordnung, Keycloak: **Email verified** am Konto), oder es gibt in JF-Manager schon ein Konto mit dieser Adresse. Bestehende Konten verknüpft JF-Manager aus Sicherheitsgründen nicht automatisch. Auch **Gruppen-Mapping voraussetzen** ohne passende Gruppe führt hierher. |
| „Der Anmeldedienst hat den nötigen zweiten Faktor nicht bestätigt.“ | Die Person hat dort keinen zweiten Faktor. In authentik außerdem die Validierungsschwelle prüfen, in Keycloak den Browser Flow des Clients und die beiden Stufen. |
| Bei der Probeanmeldung zeigt der Anmeldedienst einen Fehler und das Fenster bleibt offen | Rücksprungadresse und Client ID vergleichen. |
| Der zweite Faktor lässt sich nicht auf den Anmeldedienst umstellen | Beide Prüfungen im Assistenten mit demselben Konto durchführen und innerhalb von 30 Minuten speichern. |
| Bei der Bestätigung öffnet sich kein Fenster | Der Browser blockiert Popups. Für die Adresse von JF-Manager erlauben oder **Im selben Fenster fortfahren** wählen; dann gehen nicht gespeicherte Eingaben verloren und die Aktion muss wiederholt werden. |
| Anmeldung klappt, aber Rollen fehlen | **Groups Claim** und Gruppennamen vergleichen. In Keycloak muss **Full group path** aus sein. |
| Nach der Abmeldung beim Anmeldedienst bleibt JF-Manager offen | Abmeldeadresse vergleichen. In Keycloak muss **Front channel logout** aus sein, in authentik die Methode **Back-channel** gewählt. Der Anmeldedienst muss JF-Manager erreichen und dessen Zertifikat vertrauen. |
| Mit authentik müssen sich alle täglich neu anmelden | **Sessionsdauer** der Stage `default-authentication-login` erhöhen, siehe [Sitzungsdauer festlegen](#authentik). |
| JF-Manager verlangt trotz Umstellung einen eigenen zweiten Faktor | Die Freischaltung auf dem Server fehlt oder JF-Manager wurde danach nicht neu gestartet. |

## Konto sperren

Ein gesperrtes Konto kann sich nicht mehr neu anmelden. Ob auch eine laufende Sitzung in JF-Manager endet, hängt vom Anmeldedienst ab. Voraussetzung ist die eingetragene Abmeldeadresse.

| Anmeldedienst | Laufende Sitzung beenden |
| --- | --- |
| **authentik** | Endet beim Deaktivieren des Kontos von selbst, meist nach wenigen Sekunden. |
| **Keycloak** | **Endet beim Deaktivieren nicht.** Zusätzlich beim Benutzer im Reiter **Sessions** alle Sitzungen abmelden. |

Soll jemand sicher sofort keinen Zugriff mehr haben, deaktiviert das Konto zusätzlich in JF-Manager unter **Benutzer**.

Spätestens nach 30 Tagen müssen sich SSO-Konten neu beim Anmeldedienst anmelden. Verkürzen könnt ihr das unter **Einstellungen → Anmeldung & Sicherheit → Sitzungen**. Verwaltungskonten melden sich ohnehin öfter neu an.

Technische Einzelheiten stehen unter [Sitzungen, MFA und Passkeys](../../operations/session-auth.md).

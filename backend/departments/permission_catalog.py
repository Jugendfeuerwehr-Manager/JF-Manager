"""Plain-language catalogue of every permission, for role templates and individual rights.

Each permission says what it allows, what it does not allow, what it needs and
whether it touches particularly protected data. The catalogue is built from the
permissions in the database, so a new permission always appears; without a
curated text it gets a generic one and lands in the technical area.
"""

from django.contrib.auth.models import Permission

AREAS = (
    ("members", "Mitglieder"),
    ("service", "Dienste und Ausbildung"),
    ("material", "Material und Bestellungen"),
    ("brigade", "Einsatzabteilung (Erprobung)"),
    ("portal", "Portal, Aufnahme und Mitgliedschaft"),
    ("communication", "Kommunikation"),
    ("administration", "Verwaltung"),
    ("technical", "Systemintern"),
)

# app_label.model -> (area, label, what the object is)
OBJECTS = {
    "members.member": ("members", "Mitglieder", "Stammdaten: Name, Alter, Eintritt, Status, Gruppe"),
    "members.parent": ("members", "Eltern", "Elternkontakte und ihre Verknüpfung zu Kindern"),
    "members.group": ("members", "Gruppen", "Gruppen innerhalb einer Abteilung"),
    "members.status": ("members", "Mitgliedsstatus", "Auswahlwerte für den Status eines Mitglieds"),
    "members.memberfielddefinition": ("members", "Zusatzfelder", "Selbst definierte Felder an Mitgliedern"),
    "members.attachment": ("members", "Anhänge an Mitgliedern", "Hochgeladene Dateien zu Mitgliedern"),
    "members.memberlist": ("members", "Listen", "Teilnehmer- und Anwesenheitslisten"),
    "members.memberlistentry": ("members", "Listeneinträge", "Einzelne Zeilen einer Liste"),
    "members.event": ("members", "Protokoll", "Einträge im Protokoll (Ereignisse an Mitgliedern)"),
    "members.eventtype": ("members", "Protokollarten", "Auswahlwerte für Protokolleinträge"),
    "documents.documenttemplate": ("members", "Dokumentvorlagen", "Word-Vorlagen für Urkunden und Serienbriefe"),
    "servicebook.service": ("service", "Dienste", "Dienstplan und Dienstbuch"),
    "servicebook.attendance": ("service", "Anwesenheit", "An- und Abwesenheit von Mitgliedern bei Diensten"),
    "servicebook.staffattendance": ("service", "Betreuer-Anwesenheit", "Anwesenheit von Betreuenden bei Diensten"),
    "training.trainingsession": ("service", "Übungseinheiten", "Geplante Übungen mit Ablauf"),
    "training.trainingblock": ("service", "Übungsbausteine", "Bausteine innerhalb einer Übung"),
    "training.trainingblockmaterial": ("service", "Materialbedarf", "Material, das eine Übung braucht"),
    "training.trainingdebrief": ("service", "Nachbereitungen", "Rückblick nach einer Übung"),
    "training.trainingmedia": ("service", "Übungsanhänge", "Dateien und Bilder zu Übungen"),
    "training.trainingtemplate": ("service", "Übungsvorlagen", "Wiederverwendbare Übungsabläufe"),
    "training.trainingtemplateblock": ("service", "Vorlagenbausteine", "Bausteine einer Übungsvorlage"),
    "training.libraryblock": ("service", "Bibliothek", "Gemeinsame Bibliothek mit Übungsbausteinen"),
    "training.libraryblockcategory": ("service", "Bibliothekskategorien", "Kategorien der Bibliothek"),
    "training.libraryblocktag": ("service", "Bibliotheks-Schlagwörter", "Schlagwörter der Bibliothek"),
    "participation.sessionparticipation": ("service", "Teilnahme an Übungen", "Anmeldung und Besetzung einer Übung"),
    "participation.participationdefaults": ("service", "Teilnahme-Standards", "Voreinstellungen für Anmeldungen"),
    "participation.slot": ("service", "Positionen", "Zu besetzende Plätze und Funktionen"),
    "participation.registration": ("service", "Meldungen", "An- und Abmeldungen von Mitgliedern"),
    "participation.staffingtemplate": ("service", "Besetzungsvorlagen", "Wiederkehrende Besetzungen"),
    "participation.templateparticipation": (
        "service",
        "Teilnahme der Vorlagen",
        "Anmeldeeinstellungen von Übungsvorlagen",
    ),
    "qualifications.qualification": ("service", "Qualifikationen", "Lehrgänge und Abzeichen von Mitgliedern"),
    "qualifications.qualificationtype": ("service", "Qualifikationsarten", "Auswahlwerte für Lehrgänge und Abzeichen"),
    "qualifications.functionrequirement": (
        "brigade",
        "Funktionsbedarf",
        "Wie viele Personen eine Abteilung je Funktion braucht",
    ),
    "qualifications.specialtask": ("service", "Sonderaufgaben", "Übernommene Sonderaufgaben von Mitgliedern"),
    "qualifications.specialtasktype": ("service", "Sonderaufgaben-Arten", "Auswahlwerte für Sonderaufgaben"),
    "inventory.item": ("material", "Artikel", "Material mit Bezeichnung, Kategorie und Ausgabe"),
    "inventory.itemvariant": ("material", "Artikelvarianten", "Größen und Ausführungen eines Artikels"),
    "inventory.category": ("material", "Inventarkategorien", "Ordnung der Artikel"),
    "inventory.storagelocation": ("material", "Lagerorte", "Orte, an denen Material liegt"),
    "inventory.stock": ("material", "Bestände", "Menge je Artikel und Lagerort"),
    "inventory.transaction": ("material", "Buchungen", "Zu- und Abgänge, Ausgaben und Rücknahmen"),
    "inventory.stockbookingrequest": ("material", "Buchungsanfragen", "Vorgemerkte Bestandsbuchungen"),
    "stocktaking.stockcount": ("material", "Inventur", "Bestandsaufnahmen"),
    "stocktaking.stockcountarea": ("material", "Inventurbereiche", "Bereiche einer Inventur"),
    "stocktaking.stockcountarticle": ("material", "Inventurartikel", "Artikel einer Inventur"),
    "stocktaking.stockcountline": ("material", "Zählungen", "Gezählte Mengen einer Inventur"),
    "stocktaking.stockcountbooking": ("material", "Inventurbuchungen", "Buchungen aus einer Inventur"),
    "orders.order": ("material", "Bestellungen", "Bestellungen mit ihren Positionen"),
    "orders.orderitem": ("material", "Bestellpositionen", "Einzelne Artikel einer Bestellung"),
    "orders.orderableitem": ("material", "Bestellkatalog", "Artikel, die bestellt werden können"),
    "orders.orderstatus": ("material", "Bestellstatus", "Auswahlwerte für den Status einer Bestellung"),
    "orders.orderitemstatushistory": ("material", "Statusverlauf", "Verlauf der Statusänderungen"),
    "orders.emailtemplate": ("communication", "E-Mail-Vorlagen", "Texte für automatische E-Mails"),
    "orders.emaillayouttemplate": ("communication", "E-Mail-Layouts", "Gestaltung automatischer E-Mails"),
    "members.emailmessage": ("communication", "Rundmails", "E-Mails an Mitglieder und Eltern"),
    "members.emailrecipient": ("communication", "Rundmail-Empfänger", "Empfänger einer Rundmail"),
    "members.emailattachment": ("communication", "Rundmail-Anhänge", "Dateien an Rundmails"),
    "notifications.inboxitem": ("communication", "Eingang", "Hinweise und Aufgaben im Eingang"),
    "operations.operation": ("brigade", "Einsätze", "Einsätze mit Kräften, Fahrzeugen, Zeiten und Berichten"),
    "operations.reporttemplate": ("brigade", "Berichtsvorlagen", "Fragen im Fahrzeug- und Gesamtbericht je Einsatzart"),
    "operations.seatplan": ("brigade", "Sitzpläne", "Plätze je Fahrzeugtyp für den Fahrzeugbericht"),
    "operations.reporttextblock": ("brigade", "Berichtsbausteine", "Vorgefertigte Sätze für Einsatzberichte"),
    "operations.briefing": ("brigade", "Einweisungen", "Unterweisungen mit Teilnehmenden und Wiederholung"),
    "accidents.accidentreport": ("brigade", "Unfallmeldungen", "Verletzungen aus Einsatz oder Dienst"),
    "equipment.asset": ("brigade", "Geräte und PSA", "Einzelstücke, Schutzausrüstung und Fahrzeuge"),
    "equipment.equipmentgroup": ("brigade", "Gerätegruppen", "Ordnung der Geräte, z. B. Atemschutz"),
    "equipment.groupaccess": ("brigade", "Geräterechte je Gruppe", "Wer welche Gerätegruppe bearbeiten darf"),
    "equipment.inspectiontype": ("brigade", "Prüfarten", "Prüfungen mit Frist und Prüfpunkten"),
    "equipment.assetinspection": ("brigade", "Prüfungen", "Durchgeführte Prüfungen an Geräten"),
    "equipment.workshop": ("brigade", "Werkstätten", "Werkstätten mit Stationen"),
    "equipment.workorder": ("brigade", "Werkstattaufträge", "Defekte, Prüf- und Reinigungsaufträge"),
    "contacts.contact": ("brigade", "Adressbuch", "Behörden, Firmen, Hersteller und Prüfstellen"),
    "awards.awardrule": ("brigade", "Regeln für Ehrungen", "Wann eine Ehrung oder Beförderung fällig ist"),
    "portal.invitation": ("portal", "Portaleinladungen", "Zugänge für Eltern und Mitglieder"),
    "portal.accountlink": ("portal", "Portal-Verknüpfungen", "Welcher Portalzugang zu welcher Person gehört"),
    "portal.parentaccessextension": (
        "portal",
        "Verlängerter Elternzugriff",
        "Elternzugriff über die Volljährigkeit hinaus",
    ),
    "portal.portalpolicy": ("portal", "Portal-Freigaben", "Was Eltern und Mitglieder im Portal sehen und ändern"),
    "portal.changerequest": ("portal", "Änderungsanträge", "Im Portal beantragte Datenänderungen"),
    "portal.changelog": ("portal", "Portal-Änderungsprotokoll", "Nachweis der Änderungen aus dem Portal"),
    "admissions.admissionform": ("portal", "Aufnahmeformulare", "Online-Formulare für Aufnahmeanträge"),
    "admissions.admissionformversion": ("portal", "Formularversionen", "Veröffentlichte Stände eines Formulars"),
    "admissions.admissiontextblock": ("portal", "Textbausteine", "Wiederverwendbare Texte für Formulare"),
    "admissions.admissionvoucher": ("portal", "Aufnahme-Voucher", "Einladungscodes für Aufnahmeanträge"),
    "admissions.application": ("portal", "Aufnahmeanträge", "Eingegangene Anträge mit allen Angaben"),
    "admissions.applicationfile": ("portal", "Antragsdateien", "Dateien, die mit einem Antrag kamen"),
    "admissions.committeemeeting": ("portal", "Aufnahmesitzungen", "Sitzungen, in denen über Anträge entschieden wird"),
    "admissions.admissiondecision": ("portal", "Aufnahmebeschlüsse", "Beschlüsse zu Anträgen"),
    "admissions.seal": ("portal", "Siegel", "Fälschungssichere Nachweise der Anträge"),
    "membership.membershipevent": ("portal", "Mitgliedschaftsverlauf", "Ein- und Austritte, Übertritte"),
    "membership.statisticsprofile": ("portal", "Statistikprofile", "Zählregeln für die Jahresmeldung"),
    "membership.annualreport": ("portal", "Jahresmeldungen", "Jahresstatistik der Mitglieder"),
    "privacy.consentkind": ("portal", "Einwilligungsarten", "Wofür Einwilligungen eingeholt werden"),
    "privacy.consentrecord": ("portal", "Einwilligungen", "Erteilte und widerrufene Einwilligungen"),
    "privacy.legalpage": ("administration", "Rechtstexte", "Impressum, Datenschutzerklärung und Ähnliches"),
    "privacy.legalpageversion": ("administration", "Rechtstext-Versionen", "Veröffentlichte Stände der Rechtstexte"),
    "users.customuser": ("administration", "Benutzer", "Anmeldekonten mit Profil"),
    "auth.group": ("administration", "Rechtegruppen", "Technische Gruppen hinter den Rollenvorlagen"),
    "departments.department": ("administration", "Abteilungen", "Abteilungen der Organisation"),
    "departments.roletemplate": ("administration", "Rollenvorlagen", "Rollen und ihre Rechte"),
    "departments.userdepartmentrole": ("administration", "Abteilungszuordnungen", "Wer zu welcher Abteilung gehört"),
    "members.exportaudit": ("administration", "Exportnachweise", "Wer wann welche Daten exportiert hat"),
    "settings_manager.settingscategory": ("administration", "Einstellungen", "Einstellungen der Installation"),
    "settings_manager.ldapconfig": ("administration", "LDAP-Anbindung", "Anmeldung über ein Verzeichnis"),
    "settings_manager.ldapdepartmentrolemapping": (
        "administration",
        "LDAP-Rollenzuordnung",
        "Rollen aus dem Verzeichnis",
    ),
    "settings_manager.oidcconfig": ("administration", "OIDC-Anmeldung", "Anmeldung über einen Identitätsanbieter"),
    "settings_manager.oidcgroupmapping": (
        "administration",
        "OIDC-Rollenzuordnung",
        "Rollen aus dem Identitätsanbieter",
    ),
    "settings_manager.securitypolicy": (
        "administration",
        "Sicherheitsrichtlinie",
        "Regeln für Anmeldung und Sitzungen",
    ),
    "settings_manager.pushconfiguration": (
        "administration",
        "Push-Einrichtung",
        "Schlüssel für Push-Benachrichtigungen",
    ),
    "external_sync.syncjob": ("administration", "Datenabgleich", "Abgleich mit externen Systemen"),
    "external_sync.syncrun": ("administration", "Abgleichverlauf", "Läufe des Datenabgleichs"),
    "external_sync.syncbinding": ("administration", "Abgleich-Zuordnungen", "Verknüpfte Datensätze im Abgleich"),
}

ACTIONS = {
    "view": ("Ansehen", "{label} öffnen und lesen.", "Etwas daran ändern."),
    "add": ("Anlegen", "Neue Einträge bei {label} anlegen.", "Bestehende Einträge ändern."),
    "change": ("Ändern", "Bestehende Einträge bei {label} bearbeiten.", "Einträge löschen."),
    "delete": ("Löschen", "Einträge bei {label} löschen.", ""),
}

# Curated texts: name -> (label, allows, does not allow). Extras use the label as button text.
TEXTS = {
    "members.view_member": (
        "Ansehen",
        "Mitgliederliste und Detailseite öffnen: Name, Alter, Eintritt, Status, Gruppe, Lehrgänge.",
        "Geburtsdatum, Kontakt-, Gesundheits- und vertrauliche Angaben sehen – dafür gibt es eigene Rechte.",
    ),
    "members.add_member": (
        "Anlegen",
        "Neue Mitglieder anlegen und einer Abteilung zuordnen.",
        "Bestehende Mitglieder ändern.",
    ),
    "members.change_member": (
        "Ändern",
        "Stammdaten, Status und Gruppe ändern, Austritte und Wiedereintritte erfassen.",
        "Angaben ändern, die die Person nicht sehen darf.",
    ),
    "members.delete_member": (
        "Löschen",
        "Mitglieder endgültig löschen, solange noch kein Verlauf an ihnen hängt.",
        "Mitglieder mit Verlauf löschen – dafür ist „Anonymisieren“ da.",
    ),
    "members.manage_member_table": (
        "Ansichten und Handykarten",
        "Tabellenansichten der Mitgliederliste für alle in der Abteilung freigeben, ändern und löschen "
        "und festlegen, welche Angaben am Handy auf der Mitgliederkarte stehen.",
        "Mehr sehen als bisher – freigegebene Ansichten zeigen jedem nur, was die eigenen Rechte erlauben.",
    ),
    "members.view_member_birthday": (
        "Geburtsdatum",
        "Das genaue Geburtsdatum von Mitgliedern sehen und in Exporten und Dokumenten nutzen. "
        "Ohne dieses Recht ist nur das Alter in Jahren zu sehen.",
        "Das Geburtsdatum ändern – dafür braucht es zusätzlich „Mitglieder · Ändern“.",
    ),
    "members.view_member_contact": (
        "Kontaktdaten",
        "Adresse, Telefonnummern und E-Mail-Adressen von Mitgliedern sehen und in Listen nutzen.",
        "Diese Daten ändern – das gehört zu „Mitglieder · Ändern“.",
    ),
    "members.view_member_sensitive": (
        "Vertrauliches",
        "Bemerkungen, Ausweisnummer und Schwimmfähigkeit sehen.",
        "Gesundheitsangaben sehen.",
    ),
    "members.view_member_health": (
        "Gesundheit",
        "Allergien, Medikamente, Unverträglichkeiten und Notfallhinweise lesen, z. B. für Dienste und Fahrten.",
        "Diese Angaben exportieren oder ändern.",
    ),
    "members.export_member": (
        "Exportieren",
        "Mitgliederdaten als Tabelle herunterladen. Jeder Export wird protokolliert.",
        "Mehr Felder exportieren, als die Person sehen darf.",
    ),
    "members.anonymize_member": (
        "Anonymisieren",
        "Ausgetretene Mitglieder endgültig anonymisieren: Name und Kontaktdaten verschwinden, Statistiken bleiben.",
        "Aktive Mitglieder anonymisieren oder eine Anonymisierung rückgängig machen.",
    ),
    "members.view_parent": (
        "Ansehen",
        "Elternkontakte der Mitglieder sehen, die die Person auch sehen darf – mit Telefon und E-Mail.",
        "Eltern von Mitgliedern anderer Abteilungen sehen.",
    ),
    "members.add_parent": (
        "Anlegen",
        "Neue Elternkontakte anlegen und mit Mitgliedern verknüpfen.",
        "Portalzugänge vergeben.",
    ),
    "members.change_parent": ("Ändern", "Elterndaten ändern und Verknüpfungen zu Kindern anpassen.", "Eltern löschen."),
    "members.view_memberlist": (
        "Ansehen",
        "Gespeicherte Listen öffnen und drucken.",
        "Spalten mit Daten zeigen, die die Person nicht sehen darf.",
    ),
    "members.export_memberlist": (
        "Exportieren",
        "Listen als Tabelle herunterladen. Jeder Export wird protokolliert.",
        "Spalten exportieren, die die Person nicht sehen darf.",
    ),
    "members.view_event": ("Ansehen", "Das Protokoll mit Ereignissen an Mitgliedern lesen.", "Einträge ändern."),
    "members.manage_parent_notes": (
        "Elternrückmeldungen",
        "Einträge für Eltern sichtbar machen, schreiben und lesen, z. B. Rückmeldungen nach einem Dienst. "
        "Der Text ist verschlüsselt; jedes Einblenden wird protokolliert.",
        "Interne Einträge ohne die Rechte für das Protokoll anlegen oder ändern.",
    ),
    "members.can_send_member_emails": (
        "Rundmails senden",
        "Rundmails an Mitglieder und Eltern im eigenen Bereich verschicken.",
        "Empfänger außerhalb des eigenen Bereichs anschreiben.",
    ),
    "documents.view_documenttemplate": (
        "Ansehen",
        "Word-Vorlagen sehen, herunterladen und zusammen mit „Mitglieder · Exportieren“ für Mitglieder ausfüllen.",
        "Angaben ausgeben, die die Person nicht sehen darf.",
    ),
    "documents.add_documenttemplate": ("Anlegen", "Neue Word-Vorlagen hochladen.", "Bestehende Vorlagen ändern."),
    "servicebook.view_service": ("Ansehen", "Dienstplan und Dienstbuch lesen.", "Dienste anlegen oder ändern."),
    "servicebook.change_service": (
        "Ändern",
        "Dienste ändern, Dienstbuch-Eintrag schreiben und abschließen.",
        "Abgeschlossene Dienste wieder öffnen, wenn das gesperrt ist.",
    ),
    "servicebook.view_attendance": ("Ansehen", "Sehen, wer bei einem Dienst da war, entschuldigt oder abwesend.", ""),
    "servicebook.change_attendance": (
        "Ändern",
        "An- und Abwesenheit eintragen und korrigieren, solange der Dienst offen ist.",
        "Abgeschlossene Dienste nachträglich ändern.",
    ),
    "training.view_trainingsession": (
        "Ansehen",
        "Geplante Übungen und ihren Ablauf lesen.",
        "Übungen planen oder ändern.",
    ),
    "training.can_manage_training": (
        "Planen",
        "Übungen, Bausteine und Pläne anlegen, ändern und für Mitglieder freigeben.",
        "Die gemeinsame Bibliothek pflegen – dafür gibt es ein eigenes Recht.",
    ),
    "training.can_manage_library": (
        "Bibliothek pflegen",
        "Bausteine der gemeinsamen Bibliothek anlegen, ändern und ordnen. Gilt für alle Abteilungen.",
        "Übungen einer Abteilung planen.",
    ),
    "qualifications.view_all_qualifications": (
        "Alle sehen",
        "Qualifikationen aller sichtbaren Mitglieder sehen, nicht nur die eigenen.",
        "Qualifikationen eintragen oder ändern.",
    ),
    "qualifications.manage_qualifications": (
        "Verwalten",
        "Lehrgänge und Abzeichen bei Mitgliedern eintragen, ändern und entfernen.",
        "Neue Qualifikationsarten festlegen.",
    ),
    "qualifications.manage_functionrequirement": (
        "Bedarf festlegen",
        "Je Funktion festlegen, wie viele Personen die Abteilung braucht und welche Nachweise nötig sind.",
        "Nachweise eintragen oder medizinische Nachweise sehen.",
    ),
    "qualifications.view_all_specialtasks": ("Alle sehen", "Sonderaufgaben aller sichtbaren Mitglieder sehen.", ""),
    "qualifications.manage_specialtasks": ("Verwalten", "Sonderaufgaben bei Mitgliedern eintragen und ändern.", ""),
    "inventory.view_item": ("Ansehen", "Artikel, Lagerorte und Bestände sehen.", "Bestände buchen."),
    "inventory.can_rent": (
        "Ausgeben",
        "Material an Mitglieder ausgeben und zurücknehmen.",
        "Artikel anlegen oder Bestände korrigieren.",
    ),
    "inventory.add_transaction": ("Buchen", "Zu- und Abgänge im Lager buchen.", "Buchungen ändern oder löschen."),
    "inventory.discard_items": ("Aussondern", "Material als ausgesondert buchen.", ""),
    "inventory.clear_former_member_names": (
        "Namen entfernen",
        "Namen ausgetretener Mitglieder aus alten Buchungen entfernen.",
        "Buchungen selbst ändern.",
    ),
    "stocktaking.view_stockcount": ("Ansehen", "Laufende und abgeschlossene Inventuren sehen.", "Zählen oder buchen."),
    "stocktaking.add_stockcount": ("Anlegen", "Inventuren vorbereiten und starten.", "Ergebnisse buchen."),
    "stocktaking.count_stockcount": (
        "Zählen",
        "In einer laufenden Inventur Bestände zählen.",
        "Bestände selbst buchen oder die Inventur abschließen.",
    ),
    "stocktaking.book_stockcount": (
        "Buchen",
        "Gezählte Mengen als Bestandskorrektur buchen und die Inventur abschließen.",
        "",
    ),
    "operations.view_operation": (
        "Ansehen",
        "Einsätze der Abteilung mit Kräften, Zeiten und Berichten lesen.",
        "Einsätze oder Berichte ändern.",
    ),
    "operations.add_operation": (
        "Anlegen",
        "Neue Einsätze anlegen, z. B. in der Funkzentrale.",
        "Bestehende Einsätze ändern.",
    ),
    "operations.change_operation": (
        "Ändern",
        "Kräfte, Fahrzeuge, Zeiten und den Gesamtbericht eines offenen Einsatzes bearbeiten.",
        "Einsätze abschließen.",
    ),
    "operations.write_vehicle_report": (
        "Fahrzeugbericht",
        "Den Bericht eines Fahrzeugs schreiben: Besatzung, Zeiten, Atemschutz, Geräte und Mängel.",
        "Den Gesamtbericht oder Fahrzeuge anderer Abteilungen ändern.",
    ),
    "operations.finalize_operation": (
        "Abschließen",
        "Atemschutzeinsätze bestätigen und den Einsatz abschließen. Danach ändert sich der Bericht nicht mehr.",
        "Abgeschlossene Einsätze löschen.",
    ),
    "accidents.view_accidentreport": (
        "Ansehen",
        "Unfallmeldungen der Abteilung mit Gesundheitsangaben lesen. Jedes Öffnen wird protokolliert.",
        "Meldungen ändern oder abschließen.",
    ),
    "accidents.add_accidentreport": (
        "Melden",
        "Eine Verletzung aus Einsatz oder Dienst melden.",
        "Meldungen lesen, auch die eigene nach dem Absenden nicht mehr.",
    ),
    "accidents.change_accidentreport": (
        "Bearbeiten",
        "Unfallmeldungen ergänzen, als gemeldet eintragen und abschließen.",
        "Abgeschlossene Meldungen vor Ablauf der Frist löschen.",
    ),
    "orders.view_order": ("Ansehen", "Bestellungen im eigenen Bereich sehen.", "Bestellungen bearbeiten."),
    "orders.add_order": ("Anlegen", "Bestellungen anlegen und Artikel aus dem Katalog bestellen.", "Status setzen."),
    "orders.can_manage_orders": (
        "Verwalten",
        "Bestellungen aller sichtbaren Personen bearbeiten.",
        "Den Status ohne eigenes Recht ändern.",
    ),
    "orders.can_change_order_status": ("Status setzen", "Den Bearbeitungsstand von Bestellungen ändern.", ""),
    "orders.can_receive_order": ("Wareneingang", "Gelieferte Ware als eingegangen buchen.", ""),
    "portal.invite_portal_account": (
        "Einladen",
        "Eltern und Mitglieder ins Portal einladen und Zugänge beenden.",
        "Zugänge von Personen außerhalb des eigenen Bereichs verwalten.",
    ),
    "portal.review_changerequest": (
        "Prüfen",
        "Im Portal beantragte Datenänderungen annehmen oder ablehnen.",
        "Daten ohne Antrag ändern.",
    ),
    "admissions.publish_admissionform": (
        "Veröffentlichen",
        "Eine neue Formularversion für Antragstellende freischalten.",
        "",
    ),
    "admissions.view_application": (
        "Ansehen",
        "Eingegangene Aufnahmeanträge mit allen Angaben lesen, auch Gesundheitsangaben.",
        "Über Anträge entscheiden.",
    ),
    "admissions.record_decision": ("Beschließen", "Beschlüsse zu Aufnahmeanträgen erfassen.", "Anträge übernehmen."),
    "admissions.take_over_application": (
        "Übernehmen",
        "Angenommene Anträge als Mitglieder in die Mitgliederverwaltung übernehmen.",
        "Abgelehnte Anträge übernehmen.",
    ),
    "admissions.export_application": ("Exportieren", "Aufnahmeanträge herunterladen. Wird protokolliert.", ""),
    "membership.finalize_annualreport": (
        "Festschreiben",
        "Eine Jahresmeldung abschließen, sodass sie sich nicht mehr ändert.",
        "",
    ),
    "departments.can_access_all_departments": (
        "Alle Abteilungen",
        "Alle Abteilungen und die zentralen Daten erreichen – aber nur mit den übrigen Rechten.",
        "Allein irgendetwas sehen oder ändern.",
    ),
    "departments.can_manage_all_departments": (
        "Abteilungen verwalten",
        "Abteilungen anlegen, umbenennen und auflösen.",
        "",
    ),
    "departments.can_assign_roles": (
        "Rollen zuweisen",
        "Allen Benutzern jede Rolle geben und Einzelrechte vergeben.",
        "Verwaltungsrechte als Einzelrecht vergeben – das dürfen nur Superuser.",
    ),
    "departments.can_delegate_roles": (
        "Rollen weitergeben",
        "Anderen Personen freigegebene Rollen der eigenen Abteilung geben.",
        "Eigene Rechte erweitern oder Organisationsrollen vergeben.",
    ),
    "departments.can_delegate_department_leadership": (
        "Leitung weitergeben",
        "Die Abteilungsleitung an andere Personen vergeben.",
        "",
    ),
    "settings_manager.view_all_settings": ("Alle ansehen", "Alle Einstellungen lesen.", "Etwas ändern."),
    "settings_manager.change_all_settings": ("Alle ändern", "Alle Einstellungen ändern.", ""),
    "external_sync.run_syncjob": ("Ausführen", "Einen Datenabgleich starten.", ""),
    "external_sync.test_syncjob": ("Testen", "Die Verbindung eines Datenabgleichs prüfen.", ""),
    "external_sync.garbage_collect_syncjob": ("Bereinigen", "Alte Abgleichdaten bereinigen.", ""),
}

SENSITIVE = frozenset(
    {
        "members.view_member_birthday",
        "members.view_member_contact",
        "members.view_member_sensitive",
        "members.view_member_health",
        "members.manage_parent_notes",
        "members.export_member",
        "members.anonymize_member",
        "members.delete_member",
        "members.view_parent",
        "members.export_memberlist",
        "members.view_attachment",
        "admissions.view_application",
        "admissions.view_applicationfile",
        "admissions.export_application",
        "privacy.view_consentrecord",
        "operations.view_operation",
        "accidents.view_accidentreport",
        "departments.can_access_all_departments",
        "departments.can_assign_roles",
        "departments.can_delegate_roles",
        "departments.can_delegate_department_leadership",
        "users.add_customuser",
        "users.change_customuser",
        "users.delete_customuser",
        "auth.change_group",
        "settings_manager.change_all_settings",
    }
)

NEEDS = {
    "accidents.change_accidentreport": ("accidents.view_accidentreport",),
    "members.manage_member_table": ("members.view_member",),
    "members.view_member_birthday": ("members.view_member",),
    "members.view_member_contact": ("members.view_member",),
    "members.view_member_sensitive": ("members.view_member",),
    "members.view_member_health": ("members.view_member",),
    "members.manage_parent_notes": ("members.view_event",),
    "members.export_member": ("members.view_member",),
    "members.anonymize_member": ("members.view_member",),
    "members.export_memberlist": ("members.view_memberlist",),
    "members.can_send_member_emails": ("members.view_emailmessage",),
    "qualifications.manage_qualifications": ("qualifications.view_qualification",),
    "qualifications.manage_specialtasks": ("qualifications.view_specialtask",),
    "qualifications.manage_functionrequirement": ("qualifications.view_qualification",),
    "stocktaking.count_stockcount": ("stocktaking.view_stockcount",),
    "stocktaking.book_stockcount": ("stocktaking.view_stockcount",),
    "admissions.publish_admissionform": ("admissions.change_admissionform",),
    "admissions.record_decision": ("admissions.view_application",),
    "admissions.take_over_application": ("admissions.view_application",),
    "admissions.export_application": ("admissions.view_application",),
    "inventory.can_rent": ("inventory.view_item",),
    "operations.write_vehicle_report": ("operations.view_operation",),
    "operations.finalize_operation": ("operations.change_operation",),
}

TECHNICAL_TEXT = "Systeminterner Datensatz. Wird normalerweise nicht als Recht vergeben."


def _object_info(object_key, verbose):
    if object_key in OBJECTS:
        return OBJECTS[object_key]
    return ("technical", verbose, TECHNICAL_TEXT)


def _right(name, action, label, allows, not_allows, needs):
    return {
        "name": name,
        "action": action,
        "label": label,
        "allows": allows,
        "not_allows": not_allows,
        "needs": list(needs),
        "sensitive": name in SENSITIVE,
    }


def build_catalog():
    """All permissions grouped by area and object, each with a plain-language explanation."""
    objects = {}
    for permission in Permission.objects.select_related("content_type").order_by(
        "content_type__app_label", "content_type__model", "codename"
    ):
        content_type = permission.content_type
        object_key = f"{content_type.app_label}.{content_type.model}"
        model = content_type.model_class()
        verbose = str(model._meta.verbose_name_plural) if model else content_type.model
        area, label, what = _object_info(object_key, verbose)
        entry = objects.setdefault(
            object_key, {"key": object_key, "area": area, "label": label, "what": what, "rights": []}
        )
        name = f"{content_type.app_label}.{permission.codename}"
        action, _, rest = permission.codename.partition("_")
        if action in ACTIONS and rest == content_type.model:
            default_label, allows, not_allows = ACTIONS[action]
            label_text, allows_text, not_text = TEXTS.get(name, (default_label, allows.format(label=label), not_allows))
            view = f"{content_type.app_label}.view_{content_type.model}"
            needs = NEEDS.get(name, (view,) if action != "view" else ())
            entry["rights"].append(_right(name, action, label_text, allows_text, not_text, needs))
            continue
        label_text, allows_text, not_text = TEXTS.get(name, (permission.name, permission.name + ".", ""))
        entry["rights"].append(_right(name, "extra", label_text, allows_text, not_text, NEEDS.get(name, ())))

    order = {key: index for index, key in enumerate(OBJECTS)}
    areas = []
    for key, label in AREAS:
        members = sorted(
            (entry for entry in objects.values() if entry["area"] == key),
            key=lambda entry: (order.get(entry["key"], len(order)), entry["label"]),
        )
        action_order = {"view": 0, "add": 1, "change": 2, "delete": 3, "extra": 4}
        for entry in members:
            entry["rights"].sort(key=lambda right: (action_order[right["action"]], right["name"]))
        visible = [{field: value for field, value in entry.items() if field != "area"} for entry in members]
        areas.append({"key": key, "label": label, "technical": key == "technical", "objects": visible})
    return {"areas": areas}

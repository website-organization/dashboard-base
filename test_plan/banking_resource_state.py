behaviors = [
    {
        "id": "private-bank-configuration-and-bounded-aqbanking-adapter",
        "catalog_group": "bank",
        "purpose": "Bankabruf an eigene Konfiguration, geprüftes Werkzeug, Konto und begrenzte private Exportdateien binden",
        "sources": ["app/bank_configuration.py", "app/bank_client.py"],
        "expected": "Fremde Konten und unsichere Quellen abweisen; Fehler ohne vertrauliche Diagnostik ausgeben und temporäre Daten entfernen",
        "input_classes": [
            "Echte eigene Dateien mit0600/0640 gegenüber unsicheren Rechten,65535/65536/65537 Bytes und privatem eigenen Verzeichnis",
            "Fehlende/defekte JSON-Datei, falsche Container/Felder/Typen, IBAN-Prüfsumme, relativer/fehlender/verknüpfter Pfad und fremder Besitzer",
            "Kontokennung0/1/2147483647/2147483648, Intervall299/300/301/86399/86400/86401, heutiger gegenüber zukünftiger Starttag",
            "Exakte AqBanking6.9.2/Gwenhywfar5.14.1-Version, initiale Versionsprüfung ohne PIN und minimale Kindprozessumgebung",
            "Explizite Freigabecodes/PIN/TAN gegenüber9010/sonstigem Providerfehler ohne Diagnoseinhalt in Ausnahme",
            "Timeout/Interrupt/Betriebssystemfehler mit beobachtetem Kill/Wait nur des kontrollierten Kindobjekts",
            "Exakte Kontoidentität und Datumsparameter, fehlender/zu großer/fehlgeschlagener Export mit tatsächlicher Temp-Verzeichnisbereinigung",
        ],
        "dependencies": [
            "Tatsächliche JSON-/Pfad-/Rechte-/Datei-/Temp-Logik; nur Prozessstart/IPC/Signalgabe oder externe AqBanking-Kommandos kontrolliert",
            "Keine echte Bankverbindung, Schlüsseländerung oder Freigabe in Unit-Prüfungen",
        ],
        "state_changes": "Nur eigene temporäre Dateien und kontrollierte Prozessobjekte; reale Bank- und Produktionsdaten bleiben unverändert",
        "additional_required": [
            "Bankinitialisierung und echte Teilnehmerfreigabe sind externe Einrichtungsabläufe, keine wiederholbare Unit-Prüfung"
        ],
    },
    {
        "id": "actual-bank-sync-window-lease-snapshot-and-recurring-schedule",
        "catalog_group": "bank",
        "purpose": "Eigene XML-Umsätze unter echter Kontosperre und Worker-Lease atomar importieren und nur fällige fertige Abrufe neu planen",
        "sources": ["app/bank_sync.py", "app/bank_schedule.py", "app/bank_store.py"],
        "expected": "Keine Doppelbuchung bei Wiederholung; Historienlücke, Providerfehler und verlorene Lease verhindern falschen Abrufabschluss",
        "input_classes": [
            "Tatsächliche private Konfiguration, XML-Parser und isolierte PostgreSQL-Konto-/Buchungs-/Jobdaten mit kontrollierter Uhr",
            "Gleicher Umsatz zweimal, unveränderte Originaldaten, genau ein Zahlungsjob und Abrufprotokoll mit tatsächlicher Importzahl",
            "Fremdes/ungültiges Payload und verlorene Lease vor Providerzugriff; Leasewechsel beim Abruf verhindert Erfolg/Fehlerschreiben",
            "Neuer Beginn außerhalb90-Tage-Fenster gegenüber bestehendem altem Konto, historische Lücke einen Tag vor zulässiger Anschlussgrenze",
            "Providerfehler und defektes XML erhalten gespeicherten Snapshot und speichern ausschließlich Fehlertyp",
            "Deduplication je Konto; fertiger Abruf fällig±1 Mikrosekunde, fehlgeschlagen/abgebrochen/laufend nicht automatisch neu starten",
            "Vorheriger abgeschlossener Versuch und fremder laufender Auftrag bleiben bei Wiederplanung erhalten",
        ],
        "dependencies": [
            "Echte PostgreSQL-/Lease-/Kontosperr-/Parser-/Import-/Joblogik; ausschließlich externer AqBanking-Provider und Uhr kontrolliert"
        ],
        "state_changes": "Eigene entfernte PostgreSQL-Schemata und private Konfiguration; keine Bankverbindung oder echten Zahlungsdaten",
        "integration_cases": ["integration.bank_sync.ActualBankSyncCases", "integration.bank_schedule.ActualBankScheduleCases"],
        "additional_required": ["Wiederkehrender externer HBCI-Betrieb bleibt Betriebsbeobachtung; Freigaben nicht für Tests erneut auslösen"],
    },
    {
        "id": "source-interaction-script-and-stylesheet-resource-preservation",
        "catalog_group": "source",
        "purpose": "Originale Interaktionen und Skripte samt CSS-Medien begrenzt und ohne heimlichen Herkunftswechsel erfassen",
        "sources": ["app/source_behavior.py", "app/source_scripts.py", "app/source_styles.py"],
        "expected": "Passwort-/versteckte Werte nicht als Interaktionen übertragen; gemeinsame Skriptgrenze und keine Teilseite bei Einlesefehler",
        "input_classes": [
            "Elternzuordnung, relevante Attribute/Ereignisse und Text; ignorierte Vorlagen, Styles und nicht ausführbare Skripttypen",
            "Skripte/Modulvorlagen/gemischte Listen31/32/33, Groß-/Kleinschreibung von rel, Bedienelemente511/512/513",
            "Attributsumme8191/8192/8193, Inline-Skript256KiB±1, Textkürzung2048",
            "Inline-/externes Skript, doppelte Fragment-URLs, Herkunft/Port, geteilter tatsächlicher Cache und zulässiger JavaScript-MIME",
            "Fremdes Weiterleitungsziel, falscher MIME/Charset/UTF-8, Deadline/Anzahl und gesamte Skriptbytes512KiB±1",
            "Verschachtelte CSS-Imports mit Zyklus, relative Medienziele; falsches CSS/MIME/Charset,32Stylesheets und abgelaufene Frist",
        ],
        "dependencies": [
            "Tatsächliche HTML-/CSS-/URL-/Zeichensatz-/Cachelogik; ausschließlich externer HTTP-Abruf und nötige Uhrgrenze kontrolliert"
        ],
        "state_changes": "Eigene Quellobjekte und Ressourcencaches; bei ungültiger Ressource keine teilweise aktualisierte Seite zurückgeben",
        "additional_required": ["Tatsächliche Ausführung übernommener interaktiver Website-Funktionen im Browser bleibt E2E-Anforderung"],
    },
    {
        "id": "admin-table-session-storage-isolation-and-failure-recovery",
        "catalog_group": "frontend",
        "purpose": "Tabellenfilter je Admin und Tabelle erhalten und bei ungültigem/gesperrtem Browserspeicher sicher zurücksetzen",
        "sources": ["frontends/admin/table-state.ts"],
        "expected": "Kein Übertragen fremder Admin-Filter; gültiger Zustand bleibt unverändert, Speicherfehler blockieren die Oberfläche nicht",
        "input_classes": [
            "Tatsächliche TypeScript-Funktionen und JSON mit kontrollierter sessionStorage-Grenze; Unicode, Status und Seitennummer",
            "Zwei Admin-Identitäten und Tabellen mit getrennter Namensbildung ohne Überschreiben fremder Daten",
            "Fehlend, defektes JSON, null, Bool, Zahl, Text, Array sowie fehlschlagender Lese-/Schreibzugriff mit anschließender Erholung",
        ],
        "dependencies": ["Tatsächliches Node/V8 und TypeScript-Bundle; nur Browserspeicherzugriff durch isolierten In-Memory-Speicher ersetzt"],
        "state_changes": "Eigener isolierter Speicher; globale Testgrenze nach jedem Ausgang auf vorherigen Zustand zurücksetzen",
        "browser_evidence": ["Eigene17-Fälle-Prüfung mit tatsächlichen DOM-Feldern: Seiten-/Filter-/Größengrenzen und spätes Auswahlfeld bestanden"],
        "additional_required": [
            "Erhaltene Filter und geöffnete Details bei automatischer Aktualisierung im vollständigen E2E-Katalog erneut abnehmen"
        ],
    },
]

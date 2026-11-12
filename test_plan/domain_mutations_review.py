behaviors = [
    {
        "id": "actual-customer-domain-mutation-dns-revalidation-and-separate-transaction-races",
        "purpose": "Domainänderungen und DNS-Prüfungen nur zur aktuellen Kundensitzung/Version speichern und zwischenzeitliche Änderungen erhalten",
        "sources": ["app/customer_domain.py", "app/domain_refresh.py", "app/routes/customer_domains.py"],
        "expected": "Keine fremde oder veraltete Bestätigung, kein Überschreiben aktueller Domain/Zahlung und kein DNS-Ergebnis nach Leaseverlust",
        "input_classes": [
            "Echte Kunden-JSON-Routen: gleiche Domain ohne neue Jobs/Audits, neue Domain mit neuer Version/Besitzkennung und entwertetem DNS/TLS",
            "Erste Zuordnung mit Version0, erforderliche Bestellung, doppelte fremde Domain und unbekannter Kunde",
            "Separater Domainbesitzer-Commit zwischen Vorprüfung und Flush: echter Unique-Konflikt liefert 409, fremder Besitzer bleibt erhalten",
            "Andere Sitzung, alte/gefälschte Version, falscher Bestätigungstoken, fehlende Bestätigung und ungültige Hostnamen",
            "DNS-Erfolg und folgender Besitzfehler speichern getrennte Auditereignisse und schließen Livezugang ohne Dateien zu löschen",
            "Während kontrollierter DNS-Grenze separat committete Domain-/Versionsänderung und Zahlungsentzug werden nach erneutem Sperren erkannt",
            "Separate echte Verbindung mit zweisekündigem Locktimeout beweist freigegebene Sperren während externer Operation; fremder Commit bleibt",
            "Fehlende Zahlung oder reale gemessene Hosting-Kapazität verhindern DNS-Abruf; Periodik überspringt aktuelle/deaktivierte Vorgaben",
            "Veralteter DNS-Erfolg/Fehlbesitz mit neuer Generation; konkurrierende Version und verlorene Joblease verhindern das Speichern",
        ],
        "dependencies": [
            "Echte PostgreSQL-/API-/Sitzungs-/Datei-/Queue-/Freigabelogik; nur tatsächliche externe DNS-Antwort als Grenze kontrolliert"
        ],
        "state_changes": "Nur eigene isolierte Schemata und temporäre Releases; keine tatsächliche DNS-Änderung, Veröffentlichung oder Bankoperation",
        "integration_cases": [
            "integration.customer_domain_configuration.ActualCustomerDomainConfigurationCases",
            "integration.customer_domain_checks.ActualCustomerDomainCheckCases",
            "integration.domain_dns_refresh.ActualDomainDnsRefreshCases",
        ],
        "additional_required": ["HTML-Formulare und tatsächliche DNS-/TLS-/Hostingkette als vollständigen Kundenablauf in Karte81 abnehmen"],
    },
    {
        "id": "explicit-source-review-decisions-bound-to-assertions-execution-and-pinned-files",
        "catalog_group": "reports",
        "purpose": "Abgeschlossene Quellenreviews funktionsgenau, mit tatsächlichen Testnachweisen und unveränderten Code-/Testdateien erfassen",
        "sources": ["app/source_review.py"],
        "expected": "Kein Reviewabschluss durch Dateizuordnung/Import, übersprungene Fälle, veraltete Dateien oder pauschalen Ausnahme-Schalter",
        "input_classes": [
            "Konkrete Entscheidung für Repository/Pfad/Funktion, Code-/Testhashes, notwendige Test-IDs/Fallmengen und dokumentierte Grenzen",
            "Fehlende/doppelte/fehlgeschlagene Prüfung, fehlgeschlagener Bericht, übersprungene/leere/zu wenige Fälle und nur importierte Funktion",
            "Geänderte oder fehlende Quell-/Testdatei entwertet ausschließlich betroffene Entscheidung; fremde Funktion übernimmt keine Freigabe",
            "Quellhashes vor/nach dem CLI-Lauf binden den Bericht; ungebundene/veraltete Berichte und Änderungen während des Laufs sind ungültig",
            "Fehlende Begründung, unaufgerufener Test oder unbegründete fehlende Zweige bleiben offen; boolesche Abdeckungsausnahme unzulässig",
            "Erste drei DNS-Funktionen anhand tatsächlicher vorliegender Zeilen-/Zweigabdeckung und bekannter Testassertionen einzeln protokollieren",
        ],
        "dependencies": [
            "Unit: tatsächliche Entscheidungslogik mit eigenen strukturierten Test-/Abdeckungsdaten; Offline-Bericht liest reale Artefakte"
        ],
        "state_changes": "Keine Geschäftsdaten; nur tatsächliche Offline-Inventarberichte",
        "additional_required": [
            "Übrige relevante Funktionen weiter konkret reviewen; drei geprüfte Funktionen erklären nicht das ganze Projekt für fertig"
        ],
    },
]

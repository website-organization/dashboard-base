behaviors = [
    {
        "id": "domain-record-protocol-and-signed-confirmation",
        "catalog_group": "domain",
        "purpose": "Domainvorgaben, Produktivartefakte und signierte Kundenbestätigung an exakte Typen, Identität und Grenzen binden",
        "sources": ["app/domain_records.py", "app/hosting_record.py", "app/domain_tokens.py"],
        "expected": "Ungültige Container/Versionen geben False statt Ausnahme; nur vollständige aktuelle eigene Bestätigung zulassen",
        "input_classes": [
            "Version als Liste/Objekt/Bool/Text, fehlende/zusätzliche Felder, Generation 1 und 2^63-1 samt Nachbarn",
            "Aktiv/deaktiviert/Legacy, kanonische Domain und eigene konkrete Artefaktkennung",
            "Paketgröße 1 und 256MiB samt Nachbarn, Reserve inklusive Betriebspuffer, sichere Ganzzahlgrenzen",
            "Kunde, Version, Sitzungsnonce, gefälschter Inhalt und Bestätigungsalter 1799/1800/1801 Sekunden",
        ],
        "dependencies": ["tatsächlicher itsdangerous-Signierer mit isoliertem Flask-Kontext; nur Zeit gezielt kontrolliert"],
        "state_changes": "Nur isolierter Sitzungsnonce; Domain-/Kapazitätsvorgaben bleiben unverändert",
        "additional_required": ["Weitere tatsächliche Deploymentnachweis-/Git-/Controllerfehlerpfade gesondert prüfen"],
    },
    {
        "id": "actual-domain-capacity-permit-and-worker-transitions",
        "catalog_group": "domain",
        "purpose": "Hostingfreigabe an tatsächlich angenommene, bezahlte Version und aktuelle Serverreserven binden",
        "sources": [
            "app/hosting_permit.py",
            "app/domain_requests.py",
            "app/domain_artifact.py",
            "app/domain_progress.py",
            "app/domain_retry.py",
            "app/routes/hosting_authorization.py",
            "app/routes/jobs.py",
        ],
        "expected": "Nur aktuelle Freigabe ergibt 204; alte Version/Zahlung/DNS/Kapazität/Lease ablehnen und fehlerhafte Teilzustände zurückrollen",
        "input_classes": [
            "echte Portalannahme, Paketexport, gespeicherte Rechnung und tatsächliche Zuordnung eigener Test-Bankbuchung",
            "HMAC an alle Kapazitätsfelder, Server, Kunde und Release; exakter kanonischer Datensatzdigest",
            "PENDING/CONFIRMED/RELEASED, ungültige/fremde Signatur, DNS/Verifikation/Hostname/Generation/Serverversion geändert",
            "fehlende Zahlung, kaputtes/geändertes Artefakt, fehlende Bindung, veraltete oder gestörte Messung, Auftragslebenszyklus",
            "echte PostgreSQL-Sperren und Worker-Lease, Guard-Commit/Rollback, überholter Auftrag und tatsächliche Admin-Neustart-API",
        ],
        "dependencies": [
            "eigene temporäre PostgreSQL-Schemas, echte Dateien/Tar-Archive, reale HMAC- und Digest-Berechnung",
            "DNS und Healthchecks sind gespeicherte Voraussetzungen; keine echte Bank, externe Domain, TLS oder Veröffentlichung behaupten",
            "eigene Mailaufträge bleiben ungesendet in isolierter Queue; kein Worker oder externer Workflow gestartet",
        ],
        "state_changes": "Eigene Reservierung, Version und Freigabe; Neustart erhält Artefakt/Kapazität und historischen fehlgeschlagenen Versuch",
        "integration_cases": [
            "integration.domain_authorization.ActualDomainAuthorizationCases",
            "integration.domain_transitions.ActualDomainTransitionCases",
        ],
        "additional_required": [
            "Git-Domainregister, reale Rückmeldungsdateien und begrenzte Fehler-/Wiederholungspfade weiter prüfen",
            "Vollständige externe Domain-/TLS-/Website-Veröffentlichung in Karte81 mit tatsächlichem Browser abnehmen",
        ],
    },
]

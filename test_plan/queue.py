behaviors = [
    {
        "id": "durable-queue-leases-and-attempts",
        "catalog_group": "jobs",
        "purpose": "Aufträge genau einem gültigen Worker zuordnen und Versuche trotz Fehler, Aufschub und Neustart nachvollziehbar erhalten",
        "sources": ["app/queue.py", "app/job_history.py", "app/build_progress.py", "app/routes/jobs.py"],
        "expected": "Alte Worker ändern keinen übernommenen Auftrag; gesperrte Zeilen werden übersprungen; nur ein paralleler Neustart gelingt",
        "input_classes": [
            "identischer Schlüssel mit anderem Payload/Typ",
            "ausstehend/laufend/beendet/abgebrochen/fehlgeschlagen",
            "aktuelle/abgelaufene/übernommene Lease und falsches Token",
            "Fehler mit Backoff, nötige Benutzeraktion, Versuchslimit und erlaubter Aufschub",
            "historischer Versuch mit belegtem Abschluss beziehungsweise unbekanntem Ende",
            "zwei echte PostgreSQL-Verbindungen und parallele tatsächliche Admin-Anfragen",
        ],
        "dependencies": ["echte PostgreSQL-Transaktionen, Zeilen- und Advisory-Sperren", "eigene temporäre Schemas ohne Worker oder Dienstzugänge"],
        "state_changes": "Dauerhafte Versuche und Auditlogs, exklusive Lease, kontrollierter Neustart; Testschema danach löschen",
        "integration_cases": [
            "integration.queue_lifecycle.ActualQueueLifecycleCases",
            "integration.queue_concurrency.ActualQueueConcurrencyCases",
            "integration.queue_history.ActualQueueHistoryCases",
        ],
        "additional_required": [
            "Build-/Update-/Domain-Neustart mit konkreter gespeicherter Version und resultierenden Freigaben separat prüfen",
            "Auftragsfilter/-detailansicht und übergreifende reale Verarbeitungskette mit Playwright abnehmen",
        ],
    }
]

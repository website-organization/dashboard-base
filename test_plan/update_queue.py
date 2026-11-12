behaviors = [
    {
        "id": "actual-authorized-update-queue-order-resume-and-worker-fencing",
        "purpose": "Nur unveränderte Portalaufträge in Kundenreihenfolge bearbeiten und verlorene Worker von Zustandsänderungen ausschließen",
        "sources": ["app/update_queue.py", "app/website_updates.py", "app/update_context.py"],
        "expected": "Keine doppelten Builds; keine Überholung früherer eigener Aufträge; getrennte Kunden und genaue Bearbeitungsfrist erhalten",
        "input_classes": [
            "exakte Integer-ID, bool/float/null/leere/fremde Felder, Überlauf und fehlender Auftrag; nachträglich veränderter Portalinhalt",
            "erster Build und Wiederaufnahme desselben Builds; WAITING_REPLY/ANSWERED unverändert; PUSHED/UNCHANGED aus fertigem Build",
            "früherer eigener PENDING-Auftrag gegenüber anderem Kunden; zwei Stunden jeweils±1 Mikrosekunde",
            "tatsächliche PostgreSQL-Kundensperre und getrennte Verbindung; Sperrfreigabe nach Ausnahme",
            "Versuch4 gegenüber5; technische Ausnahme und erforderliche manuelle Aktion; veralteter Worker ohne Änderungs-/Protokollrecht",
        ],
        "dependencies": ["echtes isoliertes PostgreSQL", "echte gespeicherte Portalnachweise", "kontrollierte Uhr nur für die exakte Zeitgrenze"],
        "state_changes": "Nur eigene temporäre Aufträge/Builds/Protokolle; kein Agent, Mailversand, Zahlungsdienst oder Hostingtransport",
        "integration_cases": ["integration.update_queue.ActualUpdateQueueCases"],
        "additional_required": [
            "Tatsächliche Agent-/Build-/Vorschaukette bleibt separater Geschäfts-E2E; diese SQL-Prüfungen ersetzen sie nicht",
            "Verbindungsabbruch beim Entsperren invalidiert den Poolzugang; simulierten Fehler nicht als echten Serverausfall ausgeben",
        ],
    },
]

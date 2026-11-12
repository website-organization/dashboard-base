behaviors = [
    {
        "id": "actual-job-owner-and-related-workflow-query",
        "catalog_group": "jobs",
        "purpose": "Auftragsberichte genau einem tatsächlichen Kunden zuordnen und zusammengehörige Arbeit ohne fremde Jobs anzeigen",
        "sources": ["app/job_context.py"],
        "expected": "Keine doppelten Auftragszeilen oder500 bei widersprüchlichem Health-Payload; Healthzuordnung folgt ausschließlich dem Slug",
        "input_classes": [
            "BUILD/PREVIEW anhand Build, UPDATE anhand Änderungsauftrag und eigener initialer/aktualisierter Build",
            "INVOICE anhand Bestellung; PAYMENT_MATCH und INVOICE-Mail anhand Rechnung; PREVIEW-Mail bleibt eigene Gruppe",
            "Domainveröffentlichung, Health-Slug, expliziter Kundenkontext, Systemauftrag und ungültiger Buildverweis",
            "Zwei Kunden mit getrennten Rechnungen/Builds, vollständige und disjunkte Gruppen und16 eindeutige Verlaufseinträge",
            "Gespeicherter Health-Auftrag mit eigenem Slug plus widersprüchlicher fremder Kunden-ID; Detail/Verlauf bleiben eindeutig",
            "Tatsächliche Admin-/Freelancer-/anonyme Detailanfragen; Leseanfragen verändern weder Auftrag noch Payload",
        ],
        "dependencies": ["Echte PostgreSQL-CASE-/Join-/Unterabfragen und tatsächliche Admin-API mit eigenen isolierten Aufträgen"],
        "state_changes": "Nur Fixtureanlage; Abfragen erhalten vorhandene DONE/FAILED-Zustände und sämtliche gespeicherten Payloads",
        "integration_cases": ["integration.job_inventory.ActualJobInventoryCases"],
        "additional_required": [
            "Neustart, Lease, Abbruch, Nebenwirkungen und Versand sind eigene Queue-/Geschäftsregeln; diese Lesegruppe löst sie nicht aus",
        ],
    }
]

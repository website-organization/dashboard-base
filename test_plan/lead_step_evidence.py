behaviors = [
    {
        "id": "lead-e2e-measured-step-evidence",
        "purpose": "Tatsächliche Browseraktionen messen und nicht ausgeführte Schritte statt erfundener Erfolge berichten",
        "sources": [
            "browser/lead-measurement.ts",
            "browser/lead-flow.ts",
            "browser/lead-execute.ts",
            "app/admin_lead_steps.py",
            "app/admin_lead_proof.py",
            "app/admin_lead_test.py",
            "app/admin_lead_recovery.py",
        ],
        "expected": "Eigener geordneter Nachweis mit begrenzten Ganzzahldauern; Fehler und übersprungene Schritte bleiben unterscheidbar",
        "input_classes": [
            "vollständige Messung",
            "Fehler nach Teilfortschritt",
            "keine/altere Messung",
            "fremde/doppelte/ungeordnete Schritte",
            "falsche Typen",
            "Einzel- und Gesamtdauer exakt an Grenze",
            "Bereinigung scheitert einmal und wird wieder aufgenommen",
        ],
        "dependencies": ["tatsächliche monotone Browseruhr", "validierter eigener Browserbericht", "isoliertes PostgreSQL und echte eigene Dateien"],
        "state_changes": "Eigene Ergebnisse trotz Bereinigungsfehler erhalten; Abschluss erst nach tatsächlich entfernter eigener Auftragsdatei",
        "unit_cases": ["app.test_cases.lead_step_evidence.LeadStepEvidenceCases"],
        "integration_cases": ["integration.lead_measurements.ActualLeadMeasurementCases"],
        "additional_required": [
            "Neue tatsächliche Desktop-/Mobil-Bedienung nach Veröffentlichung; kontrollierter Browsernachweis ist keine Geschäfts-E2E-Abnahme",
            "Versionsbindung, Website-Gesamttest-Schrittzeiten und zusätzliche unabhängige Szenarien bleiben eigenständige Anforderungen",
        ],
    },
]

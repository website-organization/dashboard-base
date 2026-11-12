behaviors = [
    {
        "id": "actual-live-lead-step-progress",
        "purpose": "Tatsächlich abgeschlossene Browseraktionen während des E2E-Laufs anzeigen, ohne daraus einen fertigen Erfolg zu machen",
        "sources": [
            "app/admin_lead_progress.py",
            "app/e2e_progress.py",
            "app/admin_test_runs.py",
            "browser/lead-progress.ts",
            "browser/lead-measurement.ts",
            "browser/lead-execute.ts",
            "browser/lead-flow.ts",
            "browser/main.ts",
            "frontends/admin/e2e-progress.ts",
        ],
        "expected": "Nur geordnete laufgebundene Schritte zählen; Abschluss und Bereinigung benötigen weiterhin den vollständigen Endnachweis",
        "input_classes": [
            "0bis6 tatsächlich abgeschlossene Schritte und aktueller Folgeschritt",
            "fehlgeschlagener Schritt ohne spätere Aktion",
            "fremde Kennung, falsche Typen, Reihenfolge, Zeitpunkt und Dateirechte",
            "Verknüpfung, FIFO, übergroße oder beschädigte Datei",
            "Übermittlungsfehler vor/nach tatsächlicher Aktion",
            "terminale oder in Bereinigung befindliche Berichte haben Vorrang",
        ],
        "dependencies": ["eigene temporäre echte Dateien", "echte Schritt-/Dateifunktionen", "isoliertes PostgreSQL für Rollen-/API-Prüfungen"],
        "state_changes": "Native atomare Fortschrittsdatei; Lese-API verändert weder SQL-Bericht noch Geschäftsdaten",
        "unit_cases": [
            "app.test_cases.lead_progress.LeadProgressCases",
            "app.test_cases.lead_progress_files.LeadProgressFileCases",
            "frontend-live-lead-measurement",
            "frontend-live-lead-progress-files",
        ],
        "integration_cases": ["integration.lead_progress.ActualLeadProgressCases"],
        "additional_required": [
            "Actual native Desktop/Mobil-Lauf muss Zwischenfortschritt und vollständige spätere Bereinigung bestätigen",
            "Website-Gesamttest benötigt eigene Phasen-/Zeitnachweise; diese Lead-Prüfung behauptet sie nicht",
        ],
    },
]

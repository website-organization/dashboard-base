behaviors = [
    {
        "id": "recorded-e2e-software-and-publication-versions",
        "purpose": "Tatsächlich ausgeführte Backend-/Browser-/Seitenversionen und geprüfte Website-Pakete nachvollziehbar anzeigen",
        "sources": [
            "app/e2e_versions.py",
            "app/e2e_release_records.py",
            "app/admin_test_runner.py",
            "app/admin_lead_proof.py",
            "app/mock_browser_proof.py",
            "app/routes/e2e_tests.py",
            "browser/software-versions.ts",
            "frontends/admin/e2e-report-metadata.ts",
            "scripts/publish_images.py",
        ],
        "expected": "Startzeit und Version vor frühem Fehler sichern; Wiederaufnahme ergänzt echte Änderungen, GET erfindet keine alten Versionen",
        "input_classes": [
            "voller kleiner Hex-Commit oder ausdrücklich lokaler Entwicklungsstand; fehlende/falsche Werte und Zeilenenden",
            "früher Browserausfall vor erstem Bericht",
            "gleiche Version erneut und tatsächlicher Versionswechsel bei Wiederaufnahme",
            "32Nachweise±1, falsche Komponenten/Felder/Typen und doppelte Paare",
            "alte Berichte ohne Versions-/Startzeitfelder",
            "angenommene Paketsequenz und eigene Website-Version aus gespeicherter Veröffentlichung",
        ],
        "dependencies": ["kontrollierte Release-Konfiguration", "eigene isolierte SQL-Daten", "echte native Browser- und Frontend-Buildfunktionen"],
        "state_changes": "Eigene Testaufträge speichern Ausführungsmetadaten; Lese-API verändert keine historischen Berichte",
        "unit_cases": [
            "app.test_cases.e2e_versions.E2EVersionCases",
            "frontend-software-release-values",
            "frontend-software-version-snapshots",
        ],
        "integration_cases": ["integration.e2e_versions.ActualE2EVersionCases"],
        "additional_required": [
            "Tatsächlichen veröffentlichten Image-Commit und native geladene Admin-/Freelancer-Versionen nach exaktem Rollout abnehmen",
            "Website-Gesamtlauf mit Versionen abnehmen; Phasen und zusätzliche Geschäftsszenarien bleiben eigene Anforderungen",
        ],
    },
]

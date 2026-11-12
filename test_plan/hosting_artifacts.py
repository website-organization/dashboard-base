behaviors = [
    {
        "id": "hosting-artifact-size-and-disappearance",
        "purpose": "Tatsächliche Dateigröße begrenzen und verschwundene Pakete vor Reservierung kontrolliert abweisen",
        "sources": ["app/hosting_allocation.py"],
        "expected": "Keine Reservierung mit Größe0; fehlendes Paket ergibt HOSTING_ARTIFACT_UNAVAILABLE statt unbehandeltem ValueError",
        "input_classes": ["fehlendes/leeres Paket", "reguläre verschachtelte Dateien", "Datei-/Verzeichnislink", "256MiB±1", "10000Einträge±1"],
        "dependencies": [
            "eigene tatsächliche temporäre Dateien",
            "sparse Dateigrößen",
            "kontrollierter bereits erfolgter Versions-/Speicherortnachweis",
        ],
        "state_changes": "Quelle unverändert lesen; bei fehlendem Paket keine Reservierung und kein Datenbankzugriff",
        "unit_cases": ["app.test_cases.hosting_artifacts.HostingArtifactBoundaryCases"],
        "additional_required": [
            "Versionsnachweis und Produktionsfallback bleiben eigene Integrationsgrenzen; Dateigrößenprüfung ersetzt diese nicht",
        ],
    },
]

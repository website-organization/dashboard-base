behaviors = [
    {
        "id": "actual-checked-preview-artifact-and-local-publisher-confirmation",
        "purpose": "Direkte Vorschau erst nach versioniertem Build, unveränderten geprüften Dateien und vollständigen Freigaben veröffentlichen",
        "sources": ["app/preview_release.py", "app/preview_publish.py"],
        "expected": "Ungültige Dateien und nachträgliche Änderungen abweisen; veröffentlichte Identität vor gespeichertem Erfolg bestätigen",
        "input_classes": [
            "echte reguläre Dateien; leer, schreibbar, Symlink und FIFO; kontrolliert abweichende effektive UID",
            "256MiB sowie10000Dateien jeweils genau und±1; echte spärliche Datei und echte Einträge statt bloßer gemockter Größen",
            "tatsächlicher Gitcommit und Quellbaum; erster Build, identischer Cache, nachträglich veränderte Bytes und fehlender Prüfschritt",
            "ungeprüfter Kandidat gegenüber vollständiger Freigabe; echte atomare lokale Veröffentlichung und exakte Bestätigung",
        ],
        "dependencies": [
            "echtes isoliertes PostgreSQL, Git und gepinnter lokaler Publisher",
            "minimales eigenes Just-Buildwerkzeug als Prozessgrenze; tatsächliche Vite-/Parserregeln durch separate native Prozessprüfungen",
            "Transport lokal umgeleitet; keine echten Schlüssel und keine SSH-Verbindung in dieser Integration",
        ],
        "state_changes": "Nur eigenes temporäres Buildverzeichnis, Speicherlinks und SQL-Buildnachweise; bestätigter alter Inhalt bleibt erhalten",
        "integration_cases": ["integration.preview_release.ActualPreviewReleaseCases"],
        "additional_required": [
            "Tatsächlicher freigegebener SSH-Transport und öffentliche Vorschau bleiben getrennte reale Geschäfts-E2E-Nachweise",
            "Die Testfixture erklärt ihre kontrollierten vorbereitenden Prüfergebnisse; sie behauptet keine eigene Browserabnahme",
        ],
    },
]

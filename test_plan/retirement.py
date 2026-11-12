behaviors = [
    {
        "id": "actual-preview-retirement-requests-and-git-scope",
        "catalog_group": "jobs",
        "purpose": "Vorschau-Löschung an Autorisierung, Version und gültige Worker-Lease binden und vorhandene Liveseiten bewahren",
        "sources": [
            "app/routes/preview_deletion.py",
            "app/preview_deletion.py",
            "app/demo_retirement.py",
            "app/demo_cleanup.py",
            "app/routes/demo_cleanup.py",
            "app/demo_cleanup_schedule.py",
            "app/demo_source_cleanup.py",
            "app/website_repository.py",
            "app/runner_commands.py",
        ],
        "expected": "Nur Admin löscht konkrete Vorschau; sichere Wiederholung, kein Quell-Push bei Livewebsite, neuem Stand oder alter Lease",
        "input_classes": [
            "Portal/Freelancer/Admin, explizite Bestätigung, exakte/falsche Version",
            "wiederholter/fehlgeschlagener Auftrag und neue unverwechselbare Bereinigungskennung",
            "eigene aktive Update-/Mailaufträge versus unveränderter veröffentlichter Build",
            "Dispatchbeginn, aktuelle Rolle, aktiver Auftrag und passende Veröffentlichung für Controller-Freigabe",
            "tatsächliches eigenes lokales Git-Remote, fremde Website und gemeinsame Dateien",
            "Liveflag oder aktive Domain trotz fehlendem Liveflag, Transaktionsfehler, geänderte Version und abgelaufene Lease",
            "SUPERSEDED vor Dispatch/nach Hosting, falsche Erfolgsquittung, echter Git-Abschluss/Retry und Leaseverlust nach Providerantwort",
        ],
        "dependencies": [
            "echte PostgreSQL-/API-Anfragen und tatsächliche Git-Clone/Commit/Push-Vorgänge gegen eigene temporäre Bare-Repositories",
            "keine tatsächlichen Hostingserver oder GitHub-Workflows; Hosting-entfernt als lokal tatsächlich entfernte Vorschau vorbereitet",
        ],
        "state_changes": "Ein Löschauftrag und eigene Abbrüche; Quelllöschung oder erhaltener Git-/Produktivstand; Fehler rollen zurück",
        "integration_cases": [
            "integration.retirement_requests.ActualRetirementRequestCases",
            "integration.retirement_source.ActualRetirementSourceCases",
            "integration.retirement_coordinator.ActualRetirementCoordinatorCases",
        ],
        "browser_evidence": ["goal-diagnostics-full-download-proof.json", "goal-form-repair-update-01-final-proof.json"],
        "additional_required": [
            "Vollständiger externer Hosting-/Workflow-Bereinigungsablauf und UI-Löschung mit/ohne Liveseite in E2E prüfen",
        ],
        "limits": ["Koordinator und Workflowzustände tatsächlich ausgeführt; nur GitHub-Transportantwort kontrolliert, Git/Dateien/SQL echt"],
    }
]

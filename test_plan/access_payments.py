behaviors = [
    {
        "id": "access",
        "purpose": "Sitzung und schreibende Anfragen schützen; Rollen und Kundenbesitz tatsächlich durchsetzen",
        "sources": ["app/access.py", "app/requests.py", "app/portal_access.py", "app/routes/authentication.py", "app/routes/customer_portal.py"],
        "expected": "Fremde Herkunft, fehlende/leere/falsche und nicht-ASCII-CSRF-Werte abweisen; keine fremden Kundenanhänge offenlegen",
        "input_classes": ["sichere/schreibende Methode", "Schema/Host/Port", "anonym/Admin/Freelancer", "eigener/fremder/veränderter Anhang"],
        "dependencies": ["Flask-Anfragekontext für reine Schutzregel", "echte PostgreSQL-Schemas und echte Routen für Rollen/Mandanten"],
        "state_changes": "Ungültige Anfrage erzeugt keinen Auftrag; bestätigter wiederholter Teststart erzeugt nur einen Auftrag",
        "integration_cases": [
            "integration.access.ActualAccessCases.test_actual_admin_and_freelancer_route_roles",
            "integration.access.ActualAccessCases.test_actual_mutation_denied_before_job_creation",
            "integration.access.ActualAccessCases.test_actual_customer_upload_cannot_cross_tenant_boundary",
        ],
        "additional_required": [
            "Weitere geschützte Routen und widerrufene Freigaben",
            "Anmeldebegrenzung und Sitzungsrotation",
            "Upload-/Prompt-Grenzen",
        ],
    },
    {
        "id": "payments",
        "purpose": "Zuordnung idempotent halten und Erstattungen eindeutig mit ursprünglicher Zahlung verknüpfen",
        "sources": ["app/payment_matching.py", "app/payment_balance.py"],
        "expected": "Originale Bankwerte erhalten; keine Zuordnung ohne eindeutige Referenz/Währung und keine doppelt verwendete Erstattungsreferenz",
        "input_classes": [
            "zugeordnet/ignoriert/unzugeordnet/Erstattung",
            "null/fremde Währung/mehrdeutige Referenz",
            "Betrag/Gegenkonto/Buchungsreihenfolge",
        ],
        "dependencies": ["Zahlungs- und Buchungswertobjekte für reine Regeln", "echte Transaktionen für dauerhafte Zuordnung und Rechnungssaldo"],
        "state_changes": "Nur Zuordnung, Status und Version ändern; wiederholte identische Entscheidung erhöht Version nicht",
        "additional_required": [
            "Echte Import-Deduplizierung, Rechnungsbezug und unverändertes Dokument",
            "Teilzahlung/Vollzahlung/Überzahlung/Erstattung",
            "Gleichzeitige manuelle und automatische Zuordnung sowie Produktionsfreigabe nach Zahlungsentzug",
        ],
    },
]

behaviors = [
    {
        "id": "e2e-history-control",
        "purpose": "Bisherige E2E-Läufe vollständig erhalten und gemeinsame exklusive Ressourcen vor getrennten Parallelstarts schützen",
        "sources": ["app/e2e_history.py", "app/routes/e2e_tests.py", "app/test_start_guard.py", "app/admin_test_runs.py", "app/mock_run_state.py"],
        "expected": "Beide Historien seitenweise; Bereinigung sichtbar, fehlgeschlagene Jobs nicht grün und nur ein konkurrierender Start",
        "input_classes": ["beide Runner und alte Berichte", "Ergebnis-/Datumsfilter einschließlich Zeitumstellung", "Admin/Freelancer/anonym"],
        "dependencies": ["echte PostgreSQL-Union und Sperre", "echte HTTP-Routen", "eigene lokale Browser-Bereitschaftsdatei"],
        "state_changes": "Berichte nur lesen; Konflikt vor eigener Auftragserstellung abweisen und exakte Wiederholung idempotent halten",
        "integration_cases": ["integration.e2e_history.ActualE2EHistoryCases", "integration.e2e_control.ActualE2EControlCases"],
        "additional_required": [
            "Karte81: dauerhafte Auswahl-/Gruppensequenz statt bloßer Konfliktabweisung und zusätzliche eigenständige E2E-Szenarien",
            "Karte81: tatsächliche Schrittzeiten/Softwareversion, vollständige Ablaufzuordnung und wiederaufnehmbare Bereinigung abnehmen",
            "Karte81: neue Historien-/Galerie-/Modalsteuerung mit echten Desktop-/Mobilbildern, Tastatur und Filtern im Browser prüfen",
        ],
    },
    {
        "id": "e2e-history-ui",
        "purpose": "Gemeinsame E2E-Historie mit Filtern, zugänglichem Berichtmodal, echten Bildvorschauen und sichtbaren Abbruchaktionen bedienen",
        "sources": [
            "frontends/admin/e2e-history.ts",
            "frontends/admin/e2e-history-render.ts",
            "frontends/admin/e2e-layout.ts",
            "frontends/admin/e2e-run-dialog.ts",
            "frontends/admin/e2e-dialog-focus.ts",
            "frontends/admin/e2e-gallery.ts",
        ],
        "expected": "Filter und Berichttab über Aktualisierung erhalten; 320px ohne Überlauf; Tab-Fokus, Zoom, Download und Aktionsfehler sichtbar",
        "input_classes": ["leere/mehrseitige Historie", "Szenario/Ergebnis/Datum", "fehlende/zwei echte Bilder", "Abbruch/401/Wiederholung"],
        "dependencies": ["tatsächlicher Playwright-Browser", "echte lokale API", "eindeutig zugeordnete, anschließend entfernte UI-Fixtures"],
        "state_changes": "Nur eigene Darstellungs-Fixtures und deren Cancel-Audit; keine Geschäfts-E2E-Ausführung durch diese Browserabnahme",
        "browser_evidence": ["goal-e2e-history-browser-result.json", "goal-e2e-action-error-browser.json", "goal-e2e-history-proof.json"],
        "additional_required": [
            "Karte81: einheitlicher Katalog mit letzter Prüfung, Voraussetzungen und dauerhafter Auswahl-/Gruppensteuerung",
            "Karte81: echte Geschäftsabläufe, Softwareversionen, Schrittzeiten, Protokolle und wiederaufnehmbare Bereinigung integrieren",
        ],
    },
]

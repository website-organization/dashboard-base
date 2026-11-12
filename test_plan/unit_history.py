behaviors = [
    {
        "id": "unit-history-control",
        "purpose": "Alle Unit-Läufe seitenweise erhalten und laufende Ausführung unabhängig von der betrachteten Seite anzeigen",
        "sources": ["app/unit_history.py", "app/routes/admin_tests.py"],
        "expected": "Nur Admins lesen echte Unit-Berichte; Erfolg, Fehler und Abbruch erhalten; Lead-/Fremdaufträge nicht beimischen",
        "input_classes": [
            "leere und mehrseitige Historie mit mehr als zwanzig Läufen; alte aktive Prüfung außerhalb der neuesten Seite",
            "Bestanden, Fehlgeschlagen, Abgebrochen, Eingeplant und laufender Abbruch; fremde Auftragsart oder Lead-Prüfung",
            "Admin, Freelancer und anonyme Sitzung; ungültige Seitengröße, Seitennummer und Integerüberlauf",
        ],
        "dependencies": ["tatsächliche PostgreSQL-JSON-Filter", "echte HTTP-Routen und Sitzung", "eigene isolierte Testdaten"],
        "state_changes": "Read-only Historienzugriff erhält alle gespeicherten Auftragspayloads; keine Tests durch Lesezugriff starten",
        "integration_cases": ["integration.unit_history.ActualUnitHistoryCases"],
        "additional_required": [],
    },
    {
        "id": "unit-catalog-history-ui",
        "purpose": "Katalog, bisherigen Verlauf und aktuelle Unit-Ausführung getrennt bedienen, ohne Auswahl oder Ergebnisse zu verlieren",
        "sources": [
            "frontends/admin/unit-layout.ts",
            "frontends/admin/unit-history.ts",
            "frontends/admin/tests.ts",
            "frontends/admin/test-layout.ts",
            "frontends/admin/unit-cases.ts",
        ],
        "expected": "Auswahl und aufgeklappte Berichte erhalten; aktive Prüfung sichtbar; alte Ergebnisse und Downloads zugänglich",
        "input_classes": [
            "Katalog/Verlauf per Klick und Tastatur; Ansichtswechsel und Neuladen; erste, zweite und ältere Verlaufsseite",
            "tatsächlicher erfolgreicher Unit-Lauf, laufender Abbruch und abgeschlossener Abbruch mit Bericht",
            "unveränderter Bericht bei Aktualisierung, aufgeklappte Eingabefälle, Download und 320px-Mobilansicht",
        ],
        "dependencies": ["tatsächlicher Playwright-Browser", "echte lokale API und eigener isolierter Unit-Lauf"],
        "state_changes": "Nur eigene Unit-Aufträge und gespeicherte Navigationsansicht; keine Geschäftsdaten durch Unit-Prüfungen ändern",
        "browser_evidence": [
            "goal-unit-history-navigation.json",
            "goal-unit-history-local-unit-result.json",
            "goal-unit-history-cancel-result.json",
        ],
        "additional_required": ["Nach Veröffentlichung dieselbe Katalog-/Verlaufssteuerung gegen den tatsächlichen öffentlichen Release prüfen"],
    },
]

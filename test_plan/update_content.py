behaviors = [
    {
        "id": "update-content-and-function-transfer-boundaries",
        "catalog_group": "update-content",
        "purpose": "Änderungen an eigenen Website-Inhalten ohne defekte Verweise oder ungefragte Formularänderungen prüfen",
        "sources": ["app/update_validation.py"],
        "expected": "Explizite neue Verweise zulassen; bestehende Formulare erhalten, ungültige Ziele und fehlende mobile Metadaten abweisen",
        "input_classes": [
            "leere und wiederholte URLs, Textinterpunktion, mailto und internationale Telefonnummern",
            "eigene Seiten, Verzeichniseinstiege, Mediendateien und URL-kodierte Unicode-Anker",
            "fehlende Seite oder Fragment, absolutes lokales Ziel und unbekanntes externes Ziel",
            "erhaltenes, entferntes, verändertes oder neu eingefügtes Formular",
            "Fehleranzahl29/30/31, fehlender Viewport und unveränderte ursprüngliche Quelldaten",
        ],
        "dependencies": ["eigene temporäre AgentWorkspace-Dateien", "tatsächlicher SourceDocument-HTML-Parser"],
        "state_changes": "Keine; Validator und Quellaufnahme dürfen weder Originalnachweis noch Websitebytes ändern",
        "additional_required": [
            "Tatsächliche Formularübermittlung wird hier nicht geprüft; Browser-/Agenten-Verarbeitungskette gehört zu Karte81.",
            "Keine Netzwerkanfrage, Veröffentlichung, Kundenmail oder produktive Datenbankmutation durch diese Unit-Prüfungen.",
        ],
    }
]

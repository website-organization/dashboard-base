behaviors = [
    {
        "id": "portal-input-and-upload-integrity",
        "catalog_group": "portal",
        "purpose": "Autorisierte Kundenänderung mit gültigem Text und geprüften Anhängen eindeutig und unverändert speichern",
        "sources": ["app/portal_validation.py", "app/portal_uploads.py", "app/portal_questions.py", "app/portal_updates.py"],
        "expected": "Ungültige Eingaben vor Speicherung abweisen; identischer Auftrag bleibt idempotent und bindet Kunde, Text und Anhänge",
        "input_classes": [
            "1/11999/12000/12001 Zeichen, leer, Unicode, NUL/Steuerzeichen und falsche Typen",
            "32-stellige kleine Hexkennung und ungültige Grenz-/Formatwerte",
            "Rückfrage-ID, genaue Integergrenzen, Anhänge und Antwortkontext",
            "0/7/8/9 Dateien, leere Auswahl versus leere Datei",
            "tatsächliche PNG/JPEG/WebP/GIF-Dateien mit falschen Metadaten sowie beschädigte/unzulässige Inhalte",
            "Dateigröße 6 MiB ±1 Byte, Gesamtgröße 32 MiB ±1 Byte, Dateiname und exakter SHA-256",
            "identischer/veränderter wiederholter Auftrag, aktiver Auftrag und abgelaufener/widerrufener Kundenzugriff",
            "zwei tatsächlich parallele Verbindungen mit gleichem/verschiedenem Auftragsschlüssel; Transaktionsfehler und erfolgreicher Retry",
        ],
        "dependencies": ["Pillow prüft echte Bildbytes", "echte PostgreSQL-Schemas und API-Routen für Auftrag/Anhang/Job und Kundenzugriff"],
        "state_changes": "Ein Auftrag mit einem Job; keine Teilobjekte nach ungültiger Eingabe; temporäre Integrationsschemas werden gelöscht",
        "unit_cases": ["app.test_cases.portal_values.PortalValueCases", "app.test_cases.portal_uploads.PortalUploadCases"],
        "integration_cases": ["integration.portal_updates.ActualPortalUpdateCases", "integration.portal_concurrency.ActualPortalConcurrencyCases"],
        "additional_required": [
            "Tatsächliche PDF-/Video-Werkzeugkette einschließlich Größen-, Seiten- und Decoderfehlern separat prüfen",
            "Agent-/Git-/Build-/Veröffentlichungskette samt Videoeinbettung in E2E abnehmen",
        ],
    }
]

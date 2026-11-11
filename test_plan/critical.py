from test_plan.access_payments import behaviors as access_payment_behaviors
from test_plan.controller import behaviors as controller_behaviors
from test_plan.domain_authorization import behaviors as domain_authorization_behaviors
from test_plan.frontend_values import behaviors as frontend_value_behaviors
from test_plan.hosting_reservations import behaviors as hosting_reservation_behaviors
from test_plan.media import behaviors as media_behaviors
from test_plan.portal import behaviors as portal_behaviors
from test_plan.preview_acceptance import behaviors as preview_acceptance_behaviors
from test_plan.queue import behaviors as queue_behaviors
from test_plan.retirement import behaviors as retirement_behaviors

behaviors = [
    {
        "id": "billing",
        "purpose": "Rechnungssteller validieren und Endpreise exakt aus bestätigten Einstellungen berechnen",
        "sources": ["app/offer_pricing.py", "app/billing_settings_validation.py"],
        "expected": "Ungültige Konfiguration ablehnen; Nettobetrag plus Steuer entspricht Endbetrag; Eingabe unverändert",
        "input_classes": ["netto/brutto/befreit", "0/100 Prozent und Nachbarwerte", "Cent-Rundung", "fehlend/falscher Typ/Unicode/Längengrenzen"],
        "dependencies": ["Decimal", "E-Mail-Parser"],
        "state_changes": "Keine; reine Berechnung und Validierung",
        "additional_required": ["Versionierte Speicherung über echte Admin-API", "Unveränderliche Auftragspreise und Rechnungssnapshot"],
    },
    {
        "id": "bank-values",
        "catalog_group": "bank",
        "purpose": "Bankbeträge, Buchungsdatum und eindeutige Kontoidentität prüfen",
        "sources": ["app/bank_identity.py", "app/bank_statements.py"],
        "expected": "Cent-Summe exakt; keine fremden Konten, uneindeutigen Felder, offenen Buchungen oder unsicheren XML-Entitäten importieren",
        "input_classes": [
            "positiv/negativ/null",
            "Bruch/Dezimal/Überlauf",
            "Schaltjahr/Zeitraumgrenze",
            "leeres Konto/fehlendes Konto",
            "XML-Grenzen",
        ],
        "dependencies": ["defusedxml", "Fraction", "Decimal"],
        "state_changes": "Keine; Parser liefert ausschließlich geprüfte Datensätze",
        "additional_required": [
            "Geändertes Abruffenster und Herkunftswechsel bestehender Buchungen",
            "Kontosperre und fehlerhafter Abrufabschluss mit echter isolierter DB",
        ],
    },
    {
        "id": "agent",
        "purpose": "Agentenantwort auf eigenen Website-Bereich und erlaubte Dateiinhalte begrenzen",
        "sources": ["app/agent_files.py", "app/agent_protocol.py", "app/agent_media.py"],
        "expected": "Traversal, Tooling-Änderungen, Konflikte und unbestätigte Rückfrageänderungen abweisen",
        "input_classes": [
            "eigener/fremder Slug",
            "relative/absolute Pfade",
            "Zeilen/Zeichen/UTF-8",
            "Dateianzahl/Größe",
            "Rückfrage mit/ohne Änderungen",
        ],
        "dependencies": ["Path- und URL-Parser"],
        "state_changes": "Keine; deklarative Antwort wird normalisiert",
        "additional_required": [
            "Kombinierte Dateigröße und Medienquellen",
            "Workspace-Dateisystem und tatsächliche Veröffentlichung getrennt prüfen",
        ],
    },
    {
        "id": "identity",
        "purpose": "Kundenkennung, Kundendomain und Annahmenachweis an konkrete Version binden",
        "sources": ["app/customer_identity.py", "app/domain_names.py", "app/portal_acceptance_state.py", "app/preview_requirements.py"],
        "expected": "Fremde oder veränderte Identitäten und interne Domains ablehnen; Quellversion hat Vorrang vor Commit-Fallback",
        "input_classes": [
            "ASCII-Kennung/ungültige Zeichen",
            "IDN/URL/IP/interne Domain",
            "veränderte Kunde/Build/Publikation/Paket",
            "Erstellung/Update",
        ],
        "dependencies": ["IDNA", "SHA-256", "kanonisches JSON"],
        "state_changes": "Digest-Prüfung selbst ohne Speicherung",
        "additional_required": ["Annahme, Anmeldung, Rollen und Mandantentrennung über tatsächliche API", "Freigabeablauf mit echter DB und Paketen"],
    },
    {
        "id": "jobs",
        "purpose": "Verlauf, Fehler und sichere Wiederholung ohne Verlust erzeugter Ergebnisse",
        "sources": ["app/job_inventory.py", "app/job_retry.py", "app/job_descriptions.py", "app/job_history.py"],
        "expected": "Fehler bleiben im Verlauf; aktive und ungeklärte Versandaufträge nicht neu starten; erzeugte Builds bewahren",
        "input_classes": ["laufend/wartend/fertig/fehlgeschlagen/abgebrochen", "fehlender/ungültiger Kontext", "generiert/veröffentlicht/Reparatur"],
        "dependencies": ["Zustandsobjekte", "DB-Transaktionen für persistente Übergänge"],
        "state_changes": "Reine Sperrentscheidung; Neustarts separat transaktional",
        "additional_required": [
            "Dauerhafte Versuche, Leasing, Abbruch und paralleler Neustart mit echter DB",
            "Admin-Filter und Detailansicht im Browser",
        ],
    },
    {
        "id": "hosting",
        "purpose": "Aufnahme ausschließlich nach gemessenen Reserven und konkreter Paketgröße entscheiden",
        "sources": ["app/hosting_capacity.py", "app/hosting_policy.py", "app/hosting_assessment.py", "app/hosting_history.py"],
        "expected": "Vorschauen ausschließen; Reserven nicht überbuchen; Störung und Lastspitze von Kaufbedarf unterscheiden",
        "input_classes": [
            "Paket min/max/Nachbarwerte",
            "CPU/RAM/Netz-Grenzen",
            "fehlende/veraltete Messung",
            "Warnung/Stop/Erholung",
            "mehrere Server",
        ],
        "dependencies": ["validierte Messhistorie", "ausstehende Reservierungen"],
        "state_changes": "Reine Bewertung; Zuordnung und Reservierung separat transaktional",
        "additional_required": [
            "Messvalidierung und Intervallbildung",
            "Gleichzeitige Reservierungen/eigene Reservierung/Neuzuordnung mit echter DB",
            "Collector, signierte Freigabe und Controller gegen echte eigene Quellen testen",
        ],
    },
    {
        "id": "frontend",
        "purpose": "Eigene Client-Vorlage, Messwertdarstellung und Kalenderlogik ohne Browser isoliert prüfen",
        "sources": ["openapi/templates/runtime.mustache", "frontends/admin/hosting-format.ts", "frontends/shared/statistics-period.ts"],
        "expected": "Sets als JSON-Arrays übertragen; Fehler und Antworttypen erhalten; Kalenderwochen und Monatsgrenzen exakt berechnen",
        "input_classes": [
            "undefined/null/Objekt/Set/FormData",
            "JSON/Text/Blob/204/Fehler",
            "fehlend/null Messwert",
            "Schaltjahr/Jahreswechsel/KW53",
        ],
        "dependencies": ["Node-Standardbibliothek", "nur Fetch-Transport als Testgrenze"],
        "state_changes": "Keine Geschäftsdaten; Fetch-Attrappe pro Fall zurücksetzen",
        "additional_required": [
            "Weitere testbare Frontend-Regeln sichten",
            "DOM-Steuerung und reale API separat mit Playwright abnehmen",
            "Frontend-Zeilen- und Zweigabdeckung erfassen",
        ],
    },
    {
        "id": "reports",
        "purpose": "Nur vollständig ausgeführte Prüfungen als erfolgreich anzeigen und Dienstzugänge aus Unit-Prozessen ausschließen",
        "sources": ["app/unit_result.py", "app/unit_process.py", "app/unit_reports.py"],
        "expected": "Teilfehler, Auslassungen, Setup-/Teardownfehler und ungültige Kindberichte bleiben fehlgeschlagen; Fehlerlaufzeiten erhalten",
        "input_classes": ["Teilfall besteht/scheitert", "übersprungen/erwarteter Fehler", "ungültiger Bericht", "Prozessfehler/Timeout", "Abbruch"],
        "dependencies": ["echter unittest-Lebenszyklus", "Prozessgrenze und Uhrzeit kontrolliert; Ausführungs-/Validierungslogik unverändert"],
        "state_changes": "Nur Ergebnisobjekte; keine Bank-, Mail-, Datenbank- oder Deploykonfiguration an Kindprozesse geben",
        "additional_required": ["Worker-Wiederaufnahme und persistierte Ergebnisse bei verlorener Lease mit echter isolierter DB"],
    },
]
behaviors.extend(access_payment_behaviors)
behaviors.extend(controller_behaviors)
behaviors.extend(frontend_value_behaviors)
behaviors.extend(portal_behaviors)
behaviors.extend(queue_behaviors)
behaviors.extend(hosting_reservation_behaviors)
behaviors.extend(media_behaviors)
behaviors.extend(preview_acceptance_behaviors)
behaviors.extend(retirement_behaviors)
behaviors.extend(domain_authorization_behaviors)

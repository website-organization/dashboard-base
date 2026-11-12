behaviors = [
    {
        "id": "measured-hosting-reservation-transactions",
        "catalog_group": "hosting",
        "purpose": "Kundenhosting anhand tatsächlicher gespeicherter Messhistorie ohne Überbuchung reservieren",
        "sources": ["app/hosting_reservation.py", "app/hosting_capacity.py", "app/hosting_assessment.py", "app/hosting_history.py"],
        "expected": "Vorschauen auf Dashboard ausschließen; besten messbar geeigneten Produktionsserver wählen; Reservierung atomar erhalten",
        "input_classes": [
            "mehrere Server mit unterschiedlichen CPU-Reserven und separater Vorschaurolle",
            "aktuelle/veraltete/fehlgeschlagene Messung und deaktivierter neuer Server",
            "Speicherbedarf genau am Wert und ±1 Byte einschließlich Betriebspuffer",
            "identische/widersprüchliche Website-Version und falscher Kunde/Slug",
            "bestehende Bindung, eigene ausstehende Reservierung, Freigabe und Rücknahme einer Transaktion",
            "zwei parallele Kunden bei genau einem freien Platz und parallele Wiederholung desselben Kundenauftrags",
        ],
        "dependencies": ["echte PostgreSQL-Transaktionen und Zeilensperren", "31 gespeicherte Messpunkte ohne Aufruf tatsächlicher Hosts"],
        "state_changes": "Kundenbindung und unveränderliche Reservierung; Kapazität nie negativ und keine doppelte gleiche Reservierung",
        "integration_cases": [
            "integration.hosting_reservations.ActualHostingReservationCases",
            "integration.hosting_concurrency.ActualHostingConcurrencyCases",
        ],
        "additional_required": [
            "Signierte Controllerfreigabe und Bestätigung an konkrete Domain-/Paketversion in eigener Integrationsprüfung binden",
            "Collectormessungen und produktive Veröffentlichungs-/Löschkette separat abnehmen",
        ],
    },
    {
        "id": "measured-hosting-overview-and-purchase-decision",
        "catalog_group": "hosting",
        "purpose": "Gemessene Produktionsreserven als Gesamtstatus anzeigen und technischen Fehler nicht als Kaufbedarf ausgeben",
        "sources": ["app/hosting_overview.py"],
        "expected": "Verfügbare Reserve hat Vorrang; Vorschauen und Aufnahmesperren erzeugen keinen falschen Serverkaufbedarf",
        "input_classes": [
            "AVAILABLE/PREPARE/EXHAUSTED anhand echter gespeicherter Messreihen und unveränderter Bewertungslogik",
            "Deaktivierter geeigneter Ersatzserver, ausschließlich deaktivierte Server und getrennte Vorschaurolle",
            "Fehlende/veraltete Messung, technischer Ausfall und kurze Lastspitze bleiben UNKNOWN/FAULT/BUSY",
            "Nachhaltige Erholung beendet eine Warnung; erneuter Engpass erzeugt genau eine neue Episode",
            "Serverzahl nur Information; gemessene Reserven bestimmen Aufnahme und Warnung",
        ],
        "dependencies": ["Echte isolierte PostgreSQL-Server/Messreihen; keine echte Warnmail oder künstliche Produktionsüberlastung"],
        "state_changes": "Übersicht selbst ohne Mutation; Warnung und Queue werden separat atomar gespeichert",
        "integration_cases": ["integration.hosting_warning.ActualHostingWarningCases"],
        "additional_required": [
            "Gültigkeit einzelner Messwerte, Reservierungen und tatsächliche Fernübertragung sind eigene Verhaltensgruppen",
        ],
    },
]

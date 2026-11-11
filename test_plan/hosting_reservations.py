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
    }
]

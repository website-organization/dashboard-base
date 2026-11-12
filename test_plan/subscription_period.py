behaviors = [
    {
        "id": "actual-paid-subscription-calendar-year-and-repeat",
        "purpose": "Den bezahlten Jahreszeitraum exakt und dauerhaft an die erste bezahlte Rechnung binden",
        "sources": ["app/portal_subscription.py"],
        "expected": "Unbezahlte Rechnung startet nichts; genau ein Kalenderjahr; Wiederholung verschiebt weder Anfang noch Ende",
        "input_classes": [
            "unbezahlte gegenüber bezahlter eigener Rechnung",
            "28./29.Februar und1.März im Schaltjahr sowie31.Dezember; exakte UTC-Zeit einschließlich Sekunden",
            "erneute Verarbeitung nach dem gespeicherten Ende; ursprüngliche Rechnungszuordnung und genau eine Zeile pro Kunde erhalten",
        ],
        "dependencies": ["echtes isoliertes PostgreSQL; lediglich die aktuelle Uhr kontrolliert, echte calendar-/datetime-Verarbeitung"],
        "state_changes": "Nur eigene Rechnungs-/Abonnement-Fixtures; keine Bankbuchung, echte Zahlung, Verlängerung oder Mail",
        "integration_cases": ["integration.subscription_period.ActualSubscriptionPeriodCases"],
        "additional_required": [],
        "limits": ["Zahlungszuordnung, Rückzahlung und tatsächlicher Kundenzugriff besitzen separate Zahlungs-/Portalprüfungen"],
    },
]

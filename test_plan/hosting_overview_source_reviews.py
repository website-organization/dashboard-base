reviews = {
    ("dashboard-base", "app/hosting_overview.py", "hosting_overview"): {
        "hashes": {
            "app/hosting_overview.py": "0b4ecdfe0aed3bccd7e3ca1001d3975a2559f0db2542dad3e34b3dca72e02372",
            "integration/hosting_warning.py": "f55c5254ccc69104d04733c9f6d48af7a2b9f43030969ba2403267ba2514a89a",
        },
        "reason": "Bestehende echte PostgreSQL-Prüfungen belegen alle Statuszweige, Ersatzserver, Vorschautrennung und Erholung.",
        "limits": [
            "Aufnahme folgt validierten Messwerten; Messparser und parallele Reservierungen werden in eigenen Integrationsgruppen geprüft.",
            "Keine Unit-Dopplung der bereits real ausgeführten Übersicht; Bewertung verschiedener Zustände ist kein Produktionslasttest.",
        ],
        "evidence": {
            "integration": [
                {
                    "id": "integration.hosting_warning.ActualHostingWarningCases."
                    "test_actual_missing_stale_faulty_and_short_spike_measurements_never_request_purchase",
                    "cases": 3,
                },
                {
                    "id": "integration.hosting_warning.ActualHostingWarningCases.test_actual_recovery_rearms_only_after_sustained_reserve_returns",
                    "cases": 1,
                },
                {
                    "id": "integration.hosting_warning.ActualHostingWarningCases."
                    "test_actual_spare_disabled_and_preview_servers_do_not_create_false_purchase_need",
                    "cases": 1,
                },
                {
                    "id": "integration.hosting_warning.ActualHostingWarningCases."
                    "test_actual_warning_and_queue_roll_back_together_without_consuming_episode",
                    "cases": 1,
                },
                {
                    "id": "integration.hosting_warning.ActualHostingWarningCases.test_actual_warning_creates_one_snapshot_mail_and_queue_per_episode",
                    "cases": 1,
                },
            ]
        },
    }
}

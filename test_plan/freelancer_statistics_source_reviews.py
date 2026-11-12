statistics_hashes = {
    "app/freelancer_statistics.py": "285c972cda8ceb9a91fedf716e09232232255685fd1509cba74cd5ccfb6f36a3",
    "integration/freelancer_statistics.py": "b8dd4d1fa50b969e69b4cc920e0631ff76ebb0d5ef3b62aa89d8365b76a96d71",
}

statistics_evidence = {
    "integration": [
        {
            "id": "integration.freelancer_statistics.ActualFreelancerStatisticsCases."
            "test_actual_sql_uses_assignment_berlin_days_and_limits_freelancer_to_own_commission",
            "cases": 1,
        },
        {
            "id": "integration.freelancer_statistics.ActualFreelancerStatisticsCases."
            "test_actual_date_parser_and_api_reject_invalid_period_or_identity_without_data_changes",
            "cases": 14,
        },
    ]
}

reviews = {
    ("dashboard-base", "app/freelancer_statistics.py", "statistics_period"): {
        "hashes": statistics_hashes,
        "reason": "Echte Berliner Tagesgrenzen mit23/25 Stunden, inklusive Anfang/exklusiv Ende und tatsächliche400 für ungültige Zeiträume.",
        "limits": ["Datumsfilter betrifft Zuweisungszeitpunkte; Zahlungseingang und Kalenderauswahl im Frontend sind eigene Regeln."],
        "evidence": statistics_evidence,
    },
    ("dashboard-base", "app/freelancer_statistics.py", "freelancer_statistics"): {
        "hashes": statistics_hashes,
        "reason": "Echte SQL-Zählung mit zwei Freelancern, verarbeitete/freigegebene/bezahlte Fälle und50EUR-Provision;401/403/404 erhalten.",
        "limits": ["Der Bericht zeigt bestehende Rechnungsstatus; er prüft keinen Bankabruf und führt keine Auszahlung aus."],
        "evidence": statistics_evidence,
    },
}

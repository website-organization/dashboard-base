prefix = "integration.unit_history.ActualUnitHistoryCases."
hashes = {
    "app/unit_history.py": "acab4df94946ff5a99995d7f9c710b4d98677c8f0dd65e18c43c735ef84b0136",
    "app/routes/admin_tests.py": "5956200aadd86f55c5be7b59b9e4130d2d71ba2d3cbdc37ab4109a3f3dca3ecc",
    "integration/unit_history.py": "0dafe39f8e6bff0d98b140468cdc6fcbd30a90b4a5bd6e9ac957bda64a0d0dd3",
}
evidence = [
    {"id": prefix + "test_actual_unit_history_reaches_old_reports_and_preserves_every_status_without_including_lead_or_other_jobs", "cases": 4},
    {"id": prefix + "test_actual_old_active_unit_run_remains_visible_while_browsing_newer_finished_pages", "cases": 3},
    {"id": prefix + "test_actual_unit_history_denies_other_roles_and_invalid_pages_without_exposing_reports", "cases": 7},
]

reviews = {
    ("dashboard-base", "app/unit_history.py", "unit_history"): {
        "hashes": hashes,
        "reason": "25 Unit-Läufe seitenweise, keine Fremdjobs; alte aktive Prüfung bleibt auf jeder Seite sichtbar; Payloads unverändert.",
        "limits": ["Bewertet gespeicherte Prüfberichte; tatsächliche Unit-Ausführung und Browsersteuerung haben eigene Nachweise."],
        "evidence": {"integration": evidence},
    },
    ("dashboard-base", "app/routes/admin_tests.py", "history"): {
        "hashes": hashes,
        "reason": "Echte Admin-Leseroute: anonyme/Freelancer-Sitzung abgewiesen; gültige/leere Historie und ungültige Seiteneingaben geprüft.",
        "limits": ["Bewertet gespeicherte Prüfberichte; tatsächliche Unit-Ausführung und Browsersteuerung haben eigene Nachweise."],
        "evidence": {"integration": evidence},
    },
}

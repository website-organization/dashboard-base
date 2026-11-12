control_prefix = "integration.e2e_control.ActualE2EControlCases."
guard_hashes = {
    "app/test_start_guard.py": "b43e68b19f373eccdc732c75cefbc0534850d5d314d97db0c192db8c1c718a54",
    "integration/e2e_control.py": "3d47cb023afca5fb1437c27b08f4c832e638b211069ff6c000851273af5fee50",
    "integration/e2e_fixtures.py": "cda262181159f7cc8daf0f47b2e9c9102252da6745be7db21442ef557f2bb01f",
}
guard_cases = [
    {"id": control_prefix + "test_concurrent_real_http_starts_cannot_create_both_legacy_e2e_runners", "cases": 1},
    {"id": control_prefix + "test_website_test_and_admin_tests_share_exclusive_runtime_until_reset_is_complete", "cases": 2},
    {"id": control_prefix + "test_admin_test_blocks_website_start_before_mock_data_changes_but_exact_replay_stays_idempotent", "cases": 1},
]

reviews = {
    ("dashboard-base", "app/test_start_guard.py", "lock_test_start"): {
        "hashes": guard_hashes,
        "reason": "Zwei tatsächliche HTTP-Starts mit getrennten Datenbanksitzungen treffen dieselbe Transaktionssperre; nur ein Runner entsteht.",
        "limits": [
            "Prüft Startsynchronisierung; automatische Auswahlsequenzen und Worker-/Bereinigungswiederaufnahme bleiben eigene Verhaltenseinheiten."
        ],
        "evidence": {"integration": guard_cases},
    },
    ("dashboard-base", "app/test_start_guard.py", "require_idle_test_runtime"): {
        "hashes": guard_hashes,
        "reason": "Admin-/Website-Runner und Bereinigung sperren neue Starts vor Mutationen; freie Ressource und exakte Wiederholung geprüft.",
        "limits": ["Aufrufer müssen lock_test_start bis zum Commit halten; die beiden vorhandenen Startpfade sind tatsächlich gemeinsam geprüft."],
        "evidence": {"integration": guard_cases},
    },
}

control_prefix = "integration.e2e_control.ActualE2EControlCases."
sequence_prefix = "integration.e2e_sequences.ActualE2ESequenceCases."
recovery_prefix = "integration.e2e_sequence_recovery.ActualE2ESequenceRecoveryCases."
guard_hashes = {
    "app/test_start_guard.py": "5bc38a5fbea0977c7e7828d87fb424568f139900acc9cc6918c06a831367d013",
    "integration/e2e_control.py": "3d47cb023afca5fb1437c27b08f4c832e638b211069ff6c000851273af5fee50",
    "integration/e2e_fixtures.py": "cda262181159f7cc8daf0f47b2e9c9102252da6745be7db21442ef557f2bb01f",
}
guard_hashes.update(
    {
        "integration/e2e_sequences.py": "a89feaf8c8ee643c32d591142278a5afe0c3cdb0c6bb16b7e9307207294b7885",
        "integration/e2e_sequence_recovery.py": "af6191c564a6ec1c471f6c5028c4c2d3419094d645c725f8894f742bb1bfbf5a",
        "integration/e2e_sequence_fixtures.py": "6712cf87572df57a4201ec7b56b43934746765a504fc0f0efc61d7682e9ca4d4",
    }
)
guard_cases = [
    {"id": control_prefix + "test_concurrent_real_http_starts_cannot_create_both_legacy_e2e_runners", "cases": 1},
    {"id": control_prefix + "test_website_test_and_admin_tests_share_exclusive_runtime_until_reset_is_complete", "cases": 2},
    {"id": control_prefix + "test_admin_test_blocks_website_start_before_mock_data_changes_but_exact_replay_stays_idempotent", "cases": 1},
]

guard_cases.extend(
    [
        {
            "id": sequence_prefix + "test_fifo_selection_cannot_bypass_older_selection_or_legacy_active_runtime",
            "cases": 1,
        },
        {
            "id": sequence_prefix + "test_real_worker_starts_selected_runners_in_order_and_retains_each_controlled_child_result",
            "cases": 1,
        },
        {
            "id": recovery_prefix + "test_internal_parent_exception_cannot_be_forged_without_own_current_worker_lease",
            "cases": 5,
        },
    ]
)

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
        "reason": "Gemeinsame Startsperre; nur der eigene aktuell geleaste Auswahlauftrag darf seinen nächsten exklusiven Kindtest starten.",
        "limits": ["Aufrufer müssen lock_test_start bis zum Commit halten; die beiden vorhandenen Startpfade sind tatsächlich gemeinsam geprüft."],
        "evidence": {"integration": guard_cases},
    },
}

history_prefix = "integration.e2e_history.ActualE2EHistoryCases."
history_hashes = {
    "app/e2e_history.py": "9e7565e3352004a092094e413ceeaddd6f412b16aa567770c4087e71d4e80ac5",
    "integration/e2e_history.py": "874d08d3eacf39044f003c3b3ee8a6c4e3a9e8305ebe7918baebeddf6a3848f5",
    "integration/e2e_fixtures.py": "db891cb38ee64640fca86273df5ebc96ecc074bf48491d12fd963fdc8475db31",
}
route_hashes = {**history_hashes, "app/routes/e2e_tests.py": "0b636b81f0acdb44b8dd0c195d51cc15fcf2d611707b4e8e697a6dea4665ad6f"}
progress_hashes = {
    **history_hashes,
    "app/admin_lead_progress.py": "903c78c516da098e1183abe7f025006bb1e4ba2af768c04aa1259e614a140c9d",
    "app/e2e_progress.py": "ab6623cbc283e20270fe0c6f840bcd5ebd2d26c31005595b75057a9081fdf1bd",
    "integration/lead_progress.py": "f6e8ead07310bf7531dc3a9cdfb63d32504ac2c457fd511f1312e8789d9e6828",
}
version_hashes = {
    **route_hashes,
    "app/e2e_run_details.py": "923d6c4f8ba584202e9e3fef9307630ad8a5eac35646dd0dd8de7b754afd3e39",
    "app/e2e_versions.py": "ac054cdd20f25189cfc78234a152069ffd1403b423b2f67a4a8b2beb1cb4a126",
    "app/e2e_release_records.py": "9905ab09869728beb64cf53b87e5d33a4b23b50d9c587494dd357e429eae034a",
    "integration/e2e_versions.py": "58a058343a48b5094bdd9a56f772975bbeb609a98d5758db99754375340b51c9",
}
version_prefix = "integration.e2e_versions.ActualE2EVersionCases."
lead_versions = {
    "id": version_prefix + "test_actual_lead_execution_records_release_changes_once_and_read_never_retrofits_old_runs",
    "cases": 4,
}
website_versions = {
    "id": version_prefix + "test_actual_website_worker_records_release_and_api_preserves_owned_native_and_publication_versions",
    "cases": 4,
}
live = {
    "id": "integration.lead_progress.ActualLeadProgressCases."
    "test_actual_history_selection_and_detail_show_owned_incomplete_progress_without_finishing_job_or_mutating_sql",
    "cases": 3,
}
legacy = {"id": history_prefix + "test_history_retains_all_legacy_runs_with_stable_cross_scenario_pagination_and_exact_details", "cases": 2}
dates = {"id": history_prefix + "test_history_filters_scenario_result_and_inclusive_berlin_dates_without_hiding_active_run", "cases": 3}
invalid = {"id": history_prefix + "test_history_rejects_invalid_query_and_unknown_or_non_e2e_detail_without_changing_data", "cases": 17}
roles = {"id": history_prefix + "test_history_and_details_require_actual_admin_and_preserve_failed_job_over_green_child_report", "cases": 2}
states = {"id": history_prefix + "test_active_and_previous_results_remain_distinct_and_unfinished_cancel_stays_active", "cases": 3}

reviews = {
    ("dashboard-base", "app/e2e_history.py", "history_query"): {
        "hashes": history_hashes,
        "reason": "SQL-Union beider Historien, Unit-Ausschluss, Abbruch/Fallback und fehlgeschlagener Elternjob vor grünem Kindbericht.",
        "limits": ["Bewertet gespeicherte Laufzustände; tatsächliche Geschäftsabläufe und erfolgreiche Bereinigung sind separate Runner-Nachweise."],
        "evidence": {"integration": [legacy, states, roles]},
    },
    ("dashboard-base", "app/e2e_history.py", "history_filters"): {
        "hashes": history_hashes,
        "reason": "Szenario/Ergebnis und inklusive Berliner Tage bei Zeitumstellung; falsche Formate, Überlauf und Umkehrung abweisen.",
        "limits": ["Filter betreffen die Historienseite; aktive Läufe müssen unabhängig davon sichtbar bleiben und sind separat mitgeprüft."],
        "evidence": {"integration": [dates, invalid]},
    },
    ("dashboard-base", "app/e2e_history.py", "history_summary"): {
        "hashes": progress_hashes,
        "reason": "Union-Zeilen mit Datetime-/Text-/Nullwerten über echte API-Antworten für laufende und beendete sowie beide ursprünglichen Runner.",
        "limits": ["Serialisiert typisierte Datenbankzeilen; kein Validator beliebiger JSON-Eingaben und keine erfundene Ausführungszeit."],
        "evidence": {"integration": [legacy, states, dates, live]},
    },
    ("dashboard-base", "app/e2e_history.py", "e2e_history"): {
        "hashes": history_hashes,
        "reason": "47 Läufe über fünf Seiten ohne doppelte Kennung, Filterzähler, leere letzte Seite und aktive Läufe außerhalb des Filters.",
        "limits": [
            "Seiten verwenden den aktuellen gespeicherten Zustand; dauerhaftes Ausführen ausgewählter Testgruppen bleibt eigener E2E-Auftrag."
        ],
        "evidence": {"integration": [legacy, dates, invalid, roles, states]},
    },
    ("dashboard-base", "app/routes/e2e_tests.py", "history"): {
        "hashes": route_hashes,
        "reason": "Tatsächliche GET-Route mit Admin, Freelancer und anonymer Sitzung; dieselbe serverseitige Historien-/Filterbewertung verwenden.",
        "limits": ["Berechtigung und Lese-API; Start-/Abbruch-/Bildrechte und DOM-Steuerung haben separate Nachweise."],
        "evidence": {"integration": [roles, legacy, invalid]},
    },
    ("dashboard-base", "app/routes/e2e_tests.py", "details"): {
        "hashes": version_hashes,
        "reason": "Beide gültigen Laufarten und ursprüngliche Berichte unverändert, unbekannte/zu große/Unit-Kennungen sowie fremde Rollen abweisen.",
        "limits": [
            "Erhält die bisherigen Berichtproduzenten; deren Geschäfts- und Bildnachweise werden durch den neuen Endpunkt nicht neu erfunden."
        ],
        "evidence": {"integration": [legacy, invalid, roles, lead_versions, website_versions]},
    },
}

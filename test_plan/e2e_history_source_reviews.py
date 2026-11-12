history_prefix = "integration.e2e_history.ActualE2EHistoryCases."
history_hashes = {
    "app/e2e_history.py": "0541ca1e7756442489071b2ca9fa5248a7fc9324df24f37fbbc043a27dbd5e8a",
    "integration/e2e_history.py": "874d08d3eacf39044f003c3b3ee8a6c4e3a9e8305ebe7918baebeddf6a3848f5",
    "integration/e2e_fixtures.py": "cda262181159f7cc8daf0f47b2e9c9102252da6745be7db21442ef557f2bb01f",
}
route_hashes = {**history_hashes, "app/routes/e2e_tests.py": "11ab763757a2dac274232be3cc8a7daae51716b221215cc794d06c16298cef85"}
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
        "hashes": history_hashes,
        "reason": "Union-Zeilen mit Datetime-/Text-/Nullwerten über echte API-Antworten für laufende und beendete sowie beide ursprünglichen Runner.",
        "limits": ["Serialisiert typisierte Datenbankzeilen; kein Validator beliebiger JSON-Eingaben und keine erfundene Ausführungszeit."],
        "evidence": {"integration": [legacy, states, dates]},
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
        "hashes": route_hashes,
        "reason": "Beide gültigen Laufarten und ursprüngliche Berichte unverändert, unbekannte/zu große/Unit-Kennungen sowie fremde Rollen abweisen.",
        "limits": [
            "Erhält die bisherigen Berichtproduzenten; deren Geschäfts- und Bildnachweise werden durch den neuen Endpunkt nicht neu erfunden."
        ],
        "evidence": {"integration": [legacy, invalid, roles]},
    },
}

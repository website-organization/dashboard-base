update_hashes = {
    "app/update_rebase.py": "17f0c9e022064ca7a89f6c3d5a18aa254fc5c607b149d46e78608384d8ba03de",
    "integration/update_recovery.py": "d3e51bb44de9c0c55f07518db43f9090de1e086c96dfb69495fc7ddcde51524e",
    "integration/update_recovery_fixtures.py": "2d767e09c8219fb1c8f7d681b52d2f08d746b90ceb5a4ecd4478467529a44737",
}

reviews = {
    ("dashboard-base", "app/portal_subscription.py", "ensure_subscription"): {
        "hashes": {
            "app/portal_subscription.py": "9819b905c5ab3fee426d475cd2d38365b1e16c488c413c14d72f0258dbc2c433",
            "integration/subscription_period.py": "58c1d30e41ddfb7713c7c7a24b4551413e20ccf1d1bc51e69d7f639da927fae6",
        },
        "reason": "Exaktes gespeichertes Kalenderjahr vor/am/nach Schalttag und Jahresende; unbezahlte Rechnung und unveränderte Wiederholung.",
        "limits": ["Kontrollierte UTC-Uhr und eigene echte SQL-Rechnungen; Zuordnung und tatsächliche Zahlung werden hier nicht behauptet."],
        "evidence": {
            "integration": [
                {
                    "id": "integration.subscription_period.ActualSubscriptionPeriodCases."
                    "test_paid_invoice_creates_exact_calendar_year_including_leap_day_and_never_restarts_existing_period",
                    "cases": 5,
                },
            ]
        },
    },
    ("dashboard-base", "app/mock_payment_boundary.py", "mock_payment_allowed"): {
        "hashes": {
            "app/mock_payment_boundary.py": "ba22580100d4be321323021a83ea065dc7bb08105f1e5a74613f173b54d21b4d",
            "integration/mock_payment_boundary.py": "b130eb70ca58f4d00e6c53ee26f9cb8b572bc2ef978e170c442436a9c58b880e",
        },
        "reason": "Echte SQL-Zuordnung: künstliches Ledger nur für exakt eigenen aktiven Fall, nie fremde Rechnung oder abgeschlossenen Lauf.",
        "limits": ["Nur Zuordnungsentscheidung, keine Salden-/Statusänderung; echter Bankabruf wird nicht für Regressionen ausgeführt."],
        "evidence": {
            "integration": [
                {
                    "id": "integration.mock_payment_boundary.ActualMockPaymentBoundaryCases."
                    "test_actual_invoice_matching_never_leaks_simulated_payment_across_real_or_foreign_run_boundaries",
                    "cases": 8,
                },
            ]
        },
    },
    ("dashboard-base", "app/update_rebase.py", "restart_update"): {
        "hashes": update_hashes,
        "reason": "Echte Git-Historie, begrenzte Wiederaufnahme, eigene/fremde Assets und tatsächliche SQL-Lease vor jeder Löschung.",
        "limits": ["Keine Agenten-/Netzwerkanfrage; tatsächliche neue Websiteversion bleibt separat im Geschäfts-E2E geprüft."],
        "evidence": {
            "integration": [
                {
                    "id": "integration.update_recovery.ActualUpdateRecoveryCases."
                    "test_actual_git_rebase_resets_only_owned_assets_and_keeps_bounded_prior_validation_state",
                    "cases": 3,
                },
                {
                    "id": "integration.update_recovery.ActualUpdateRecoveryCases."
                    "test_unrelated_git_history_and_lost_lease_preserve_current_commit_assets_and_recovery_snapshots",
                    "cases": 4,
                },
            ]
        },
    },
    ("dashboard-base", "app/update_rebase.py", "restore_published_update"): {
        "hashes": update_hashes,
        "reason": "Exakte aktuelle/archivierte Commitbindung, unbekannter Commit und initialer Nicht-Update-Build mit gespeichertem Gegenbeleg.",
        "limits": ["Auswahl ersetzt nur den aktuellen Speicherzustand; SQL-Prüfstand wird dabei ausdrücklich nicht neu geschrieben."],
        "evidence": {
            "integration": [
                {
                    "id": "integration.update_recovery.ActualUpdateRecoveryCases."
                    "test_published_update_restores_only_matching_prior_snapshot_without_persisting_unrelated_history",
                    "cases": 4,
                },
            ]
        },
    },
    ("dashboard-base", "app/domain_completion.py", "record_domain_problem"): {
        "hashes": {
            "app/domain_completion.py": "ccb09ee15b45c73fd9bd815af927db07fc17d0ab4155ecc33e39e5d7b0aa61e3",
            "integration/domain_recovery.py": "5abe621ff981540d40bf7ec891a3a41ea1c5fe5691d71343a33802bb7debb55e",
        },
        "reason": "Versuch4/5, manuelle Aktion, ersetzte Generation und verlorene Lease mit echter SQL-Freigabe-/Log-Unveränderlichkeit.",
        "limits": ["Aufruf ohne Worker bleibt defensiver interner Pfad; echte Zustandsänderung ist durch publication_context autorisiert."],
        "evidence": {
            "integration": [
                {
                    "id": "integration.domain_recovery.ActualDomainRecoveryCases."
                    "test_recorded_failures_respect_attempt_threshold_generation_and_worker_lease_without_replacing_release",
                    "cases": 5,
                },
            ]
        },
    },
}

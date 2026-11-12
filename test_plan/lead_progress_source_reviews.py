hashes = {
    "app/admin_lead_progress.py": "903c78c516da098e1183abe7f025006bb1e4ba2af768c04aa1259e614a140c9d",
    "app/test_cases/lead_progress.py": "a8526664a87c7c7f8553d9e858bfb6c3149aa47f025f4c20bcee888b8aaf9a20",
    "app/test_cases/lead_progress_files.py": "a1fb2894f7cbb030c388e71efa3372791ac9b7a37cecee840831a025926c1c62",
    "app/test_cases/lead_progress_fixture.py": "08ee71a30686561905f8c6a1479f05c5c75f125cfd69b45f6b3a4f833d09c93b",
    "app/unit_groups.py": "4bbf08b05799d22fec7431edf86e388c23acc05438a9300da39786e6ff50adc9",
}
prefix = "reports-live-"
invalid = {"id": prefix + "lead-progress-rejects-foreign-malformed-or-impossible-progress-without-changing-report", "cases": 26}
reviews = {
    ("dashboard-base", "app/admin_lead_progress.py", "validate_lead_progress"): {
        "hashes": hashes,
        "reason": "0bis6 geordnete Schritte, aktueller Folgeschritt, Fehlerende und exakte Zeitfenster±1µs ohne erfundene Erfolge/Zeitwerte.",
        "limits": [
            "Validierte kontrollierte Meldungen sind kein Nachweis tatsächlicher Browseraktionen; native Geschäftsabnahme bleibt erforderlich."
        ],
        "evidence": {
            "unit": [
                invalid,
                {"id": prefix + "lead-progress-reports-only-completed-prefix-and-actual-current-step", "cases": 14},
                {"id": prefix + "failed-step-is-not-passed-and-cannot-claim-a-later-active-step", "cases": 1},
                {"id": prefix + "progress-timestamp-has-exact-window-and-clock-tolerance-boundaries", "cases": 9},
            ]
        },
    },
    ("dashboard-base", "app/admin_lead_progress.py", "lead_report_progress"): {
        "hashes": hashes,
        "reason": "Reale Dateien, UID/Rechte, Link/FIFO,8192Byte±1 und Wachstum nach Metadaten prüfen; terminale Berichte bewahren.",
        "limits": [
            "Dateien gehören im Unitprozess dem eigenen Prüfnutzer; tatsächliche native UID und vollständige Bereinigung separat im E2E prüfen.",
            "Lese-Overlay verändert keine Datenbank; tatsächliche Rollen und unveränderte SQL-Daten sind separat als Integration geprüft.",
        ],
        "evidence": {
            "unit": [
                invalid,
                {"id": prefix + "lead-progress-never-overrides-terminal-cleanup-or-prior-completed-evidence", "cases": 5},
                {"id": prefix + "lead-progress-ignores-unsafe-files-without-following-links-or-waiting-on-fifo", "cases": 8},
                {"id": prefix + "progress-requires-owned-task-and-protected-actual-response-directory", "cases": 10},
                {"id": prefix + "progress-actual-read-has-exact-byte-limit-and-rejects-growth-after-metadata", "cases": 4},
            ]
        },
    },
}
